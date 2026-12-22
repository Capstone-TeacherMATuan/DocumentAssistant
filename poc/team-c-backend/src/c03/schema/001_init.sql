-- C03 backend schema (PostgreSQL 16)
-- Scope: organizational subscriptions, payment confirmation, entitlement/quota
-- enforcement (seats, storage, AI, restricted features) and debt tracking.
-- All identifiers/data are synthetic. Currency is stored as integer minor units.
-- C01 substitute: each mutating service call runs in one READ COMMITTED transaction
-- with bounded retry on serialization/deadlock errors (see service/db.py).
-- C02 substitute: tenant/actor identity comes from fixture rows in app_actors.
-- C05 substitute: debt reminders are table rows (debt_reminders), not a scheduler.

BEGIN;

CREATE TABLE schema_migrations (
    version     text PRIMARY KEY,
    applied_at  timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- C02 fixture identity (test/demo only; no real auth implementation)
-- ---------------------------------------------------------------------------
CREATE TABLE app_orgs (
    id          text PRIMARY KEY,
    name        text NOT NULL
);

CREATE TABLE app_actors (
    id          text PRIMARY KEY,
    org_id      text NOT NULL REFERENCES app_orgs(id),
    role        text NOT NULL CHECK (role IN ('owner','admin','member','finance','creditor_user','debtor_user')),
    is_org_admin boolean NOT NULL DEFAULT false,
    display_name text NOT NULL
);

-- ---------------------------------------------------------------------------
-- Plans (config/seed fixtures; distinguished from a full admin workflow)
-- ---------------------------------------------------------------------------
CREATE TABLE plans (
    code                 text PRIMARY KEY,
    name                 text NOT NULL,
    tier                 text NOT NULL CHECK (tier IN ('base','extended')),
    price_minor          bigint NOT NULL CHECK (price_minor >= 0),
    currency             char(3) NOT NULL DEFAULT 'VND' CHECK (currency = 'VND'),
    duration_days        integer NOT NULL CHECK (duration_days > 0),
    seat_limit           integer NOT NULL CHECK (seat_limit >= 1),
    storage_limit_bytes  bigint NOT NULL CHECK (storage_limit_bytes >= 0),
    features             jsonb NOT NULL DEFAULT '{}'::jsonb,
    -- per-AI-feature limits, e.g. {"summarize": 50, "extract": 20}
    ai_limits            jsonb NOT NULL DEFAULT '{}'::jsonb,
    -- restricted feature flags, e.g. {"audit_export": true}
    restricted_features  jsonb NOT NULL DEFAULT '{}'::jsonb,
    is_active            boolean NOT NULL DEFAULT true,
    created_at           timestamptz NOT NULL DEFAULT now()
);

-- Time-bound offers (FR2-D11-08). Honoured only when valid_from <= now < valid_until.
CREATE TABLE offers (
    code            text PRIMARY KEY,
    plan_code       text NOT NULL REFERENCES plans(code),
    discount_minor  bigint NOT NULL CHECK (discount_minor > 0),
    valid_from      timestamptz NOT NULL,
    valid_until     timestamptz NOT NULL,
    description     text NOT NULL DEFAULT '',
    CHECK (valid_until > valid_from)
);

-- ---------------------------------------------------------------------------
-- Subscriptions
-- States: pending_payment -> active -> expired
--                     active -> superseded (upgrade to a higher plan)
--         pending_payment -> cancelled
-- ---------------------------------------------------------------------------
CREATE TABLE subscriptions (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id            text NOT NULL REFERENCES app_orgs(id),
    plan_code         text NOT NULL REFERENCES plans(code),
    status            text NOT NULL CHECK (status IN ('pending_payment','active','expired','superseded','cancelled')),
    term_start        timestamptz,
    term_end          timestamptz,
    activated_by_payment_id uuid,
    superseded_by     uuid REFERENCES subscriptions(id),
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    CHECK ((status IN ('pending_payment','cancelled') AND term_start IS NULL AND term_end IS NULL)
        OR (status IN ('active','expired','superseded') AND term_start IS NOT NULL AND term_end IS NOT NULL AND term_end > term_start)),
    CHECK (status <> 'active' OR activated_by_payment_id IS NOT NULL)
);

-- Hard guarantee: at most one active subscription per organization.
-- Concurrent activations collide here and the loser rolls back.
CREATE UNIQUE INDEX uq_subscriptions_one_active_per_org
    ON subscriptions(org_id) WHERE status = 'active';
CREATE INDEX ix_subscriptions_org ON subscriptions(org_id, status);
-- A pending_payment subscription is unique per org too (one open checkout at a time).
CREATE UNIQUE INDEX uq_subscriptions_one_pending_per_org
    ON subscriptions(org_id) WHERE status = 'pending_payment';

-- Immutable audit trail of every state change.
CREATE TABLE subscription_events (
    id              bigserial PRIMARY KEY,
    subscription_id uuid NOT NULL REFERENCES subscriptions(id),
    from_status     text,
    to_status       text NOT NULL,
    reason          text NOT NULL,
    actor_id        text,
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- Payments (provider-agnostic order + confirmation records)
-- purpose: purchase | renewal | upgrade
-- status:  pending | confirmed | failed | expired | refunded | partially_refunded
-- ---------------------------------------------------------------------------
CREATE TABLE payments (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id             text NOT NULL REFERENCES app_orgs(id),
    subscription_id    uuid REFERENCES subscriptions(id),
    purpose            text NOT NULL CHECK (purpose IN ('purchase','renewal','upgrade')),
    plan_code          text NOT NULL REFERENCES plans(code),
    billing_periods    integer NOT NULL DEFAULT 1 CHECK (billing_periods >= 1),
    amount_minor       bigint NOT NULL CHECK (amount_minor > 0),
    currency           char(3) NOT NULL CHECK (currency = 'VND'),
    description        text NOT NULL,
    status             text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','confirmed','failed','expired','refunded','partially_refunded')),
    provider           text NOT NULL CHECK (provider IN ('mock','vnpay','momo','zalopay')),
    provider_order_ref text NOT NULL,
    offer_code         text REFERENCES offers(code),
    idempotency_key    text NOT NULL,
    created_by         text NOT NULL REFERENCES app_actors(id),
    expires_at         timestamptz NOT NULL,
    confirmed_at       timestamptz,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    UNIQUE (provider, provider_order_ref),
    UNIQUE (org_id, idempotency_key),
    CHECK (status <> 'confirmed' OR confirmed_at IS NOT NULL)
);

CREATE INDEX ix_payments_org ON payments(org_id, created_at DESC);

-- One confirmation per payment. A payment can be confirmed only once even if
-- two provider callbacks race; the unique PK makes the second insert fail.
CREATE TABLE payment_confirmations (
    payment_id             uuid PRIMARY KEY REFERENCES payments(id),
    provider               text NOT NULL CHECK (provider IN ('mock','vnpay','momo','zalopay')),
    provider_txn_ref       text NOT NULL,
    confirmed_amount_minor bigint NOT NULL,
    currency               char(3) NOT NULL,
    paid_at                timestamptz NOT NULL,
    raw_payload_digest     text NOT NULL,
    signature_verified     boolean NOT NULL DEFAULT false,
    confirmed_at           timestamptz NOT NULL DEFAULT now(),
    UNIQUE (provider, provider_txn_ref)
);

-- Every accepted or rejected webhook/callback is recorded exactly once per
-- (provider, provider_event_id). Replays are recognised here and are no-ops.
CREATE TABLE provider_events (
    id                  bigserial PRIMARY KEY,
    provider            text NOT NULL CHECK (provider IN ('mock','vnpay','momo','zalopay')),
    provider_event_id   text NOT NULL,
    payment_id          uuid REFERENCES payments(id),
    provider_txn_ref    text,
    signature_valid     boolean NOT NULL,
    event_timestamp     timestamptz,
    received_at         timestamptz NOT NULL DEFAULT now(),
    outcome             text NOT NULL CHECK (outcome IN ('applied','duplicate','rejected')),
    reject_reason       text,
    payload_digest      text NOT NULL,
    UNIQUE (provider, provider_event_id)
);

-- Provider-initiated or service-initiated refunds. Only confirmed payments can
-- be refunded; cumulative refunds cannot exceed the confirmed amount.
CREATE TABLE refunds (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    payment_id       uuid NOT NULL REFERENCES payments(id),
    org_id           text NOT NULL REFERENCES app_orgs(id),
    amount_minor     bigint NOT NULL CHECK (amount_minor > 0),
    reason           text NOT NULL,
    status           text NOT NULL CHECK (status IN ('requested','refunded','rejected')),
    provider_refund_ref text NOT NULL,
    requested_by     text NOT NULL REFERENCES app_actors(id),
    created_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (payment_id, provider_refund_ref)
);

-- Revenue ledger: each confirmed payment contributes exactly one revenue row.
-- Refunds add a negative row. Reporting sums this ledger, never payments twice.
CREATE TABLE revenue_entries (
    id            bigserial PRIMARY KEY,
    org_id        text NOT NULL REFERENCES app_orgs(id),
    payment_id    uuid REFERENCES payments(id),
    refund_id     uuid REFERENCES refunds(id),
    kind          text NOT NULL CHECK (kind IN ('confirmed','refund')),
    amount_minor  bigint NOT NULL,
    currency      char(3) NOT NULL DEFAULT 'VND',
    occurred_at   timestamptz NOT NULL DEFAULT now(),
    CHECK ((kind = 'confirmed' AND amount_minor > 0 AND payment_id IS NOT NULL AND refund_id IS NULL)
        OR (kind = 'refund' AND amount_minor < 0 AND refund_id IS NOT NULL))
);
-- A payment is counted as confirmed revenue at most once.
CREATE UNIQUE INDEX uq_revenue_one_confirmed_per_payment
    ON revenue_entries(payment_id) WHERE kind = 'confirmed';
CREATE UNIQUE INDEX uq_revenue_one_refund_per_refund
    ON revenue_entries(refund_id) WHERE kind = 'refund';

-- LOCAL MOCK PROVIDER LEDGER ONLY. This table simulates what the external
-- provider would report as paid; it is never a record of a real transaction.
-- It exists so reconciliation can be demonstrated against a provider-side view.
CREATE TABLE mock_provider_transactions (
    provider_txn_ref text PRIMARY KEY,
    provider         text NOT NULL DEFAULT 'mock' CHECK (provider = 'mock'),
    order_ref        text NOT NULL,
    amount_minor     bigint NOT NULL CHECK (amount_minor > 0),
    currency         char(3) NOT NULL,
    status           text NOT NULL CHECK (status IN ('succeeded','failed')),
    signed_payload   jsonb NOT NULL,
    signature        text NOT NULL,
    created_at       timestamptz NOT NULL DEFAULT now()
);

-- Invoice issued for a confirmed payment (one per payment, idempotent).
CREATE TABLE invoices (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    invoice_number  text NOT NULL UNIQUE,
    payment_id      uuid NOT NULL UNIQUE REFERENCES payments(id),
    org_id          text NOT NULL REFERENCES app_orgs(id),
    amount_minor    bigint NOT NULL CHECK (amount_minor > 0),
    currency        char(3) NOT NULL,
    issued_to       text NOT NULL,
    issued_at       timestamptz NOT NULL DEFAULT now()
);

-- ORG-AUTHORIZED mandate/consent for recurring renewal (policy data only; no
-- real recurring charge is ever executed against a live provider).
CREATE TABLE recurring_consents (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id         text NOT NULL REFERENCES app_orgs(id),
    subscription_id uuid NOT NULL REFERENCES subscriptions(id),
    provider       text NOT NULL CHECK (provider IN ('mock','vnpay','momo','zalopay')),
    status         text NOT NULL CHECK (status IN ('granted','revoked')),
    granted_by     text NOT NULL REFERENCES app_actors(id),
    granted_at     timestamptz NOT NULL DEFAULT now(),
    revoked_at     timestamptz,
    CHECK ((status = 'granted' AND revoked_at IS NULL) OR (status = 'revoked' AND revoked_at IS NOT NULL))
);
CREATE UNIQUE INDEX uq_recurring_consent_active
    ON recurring_consents(subscription_id) WHERE status = 'granted';

-- ---------------------------------------------------------------------------
-- Entitlement usage. Limits are snapshotted from the plan on activation and
-- copied on plan change. CHECK constraints are the last line of defence
-- against overflow; services also lock rows FOR UPDATE before checking.
-- ---------------------------------------------------------------------------
CREATE TABLE org_entitlements (
    org_id               text PRIMARY KEY REFERENCES app_orgs(id),
    subscription_id      uuid NOT NULL REFERENCES subscriptions(id),
    plan_code            text NOT NULL REFERENCES plans(code),
    seat_limit           integer NOT NULL CHECK (seat_limit >= 1),
    seats_used           integer NOT NULL DEFAULT 0 CHECK (seats_used >= 0 AND seats_used <= seat_limit),
    storage_limit_bytes  bigint NOT NULL CHECK (storage_limit_bytes >= 0),
    storage_used_bytes   bigint NOT NULL DEFAULT 0 CHECK (storage_used_bytes >= 0 AND storage_used_bytes <= storage_limit_bytes),
    restricted_features  jsonb NOT NULL DEFAULT '{}'::jsonb,
    ai_limits            jsonb NOT NULL DEFAULT '{}'::jsonb,
    ai_period            text NOT NULL DEFAULT 'monthly' CHECK (ai_period IN ('monthly')),
    updated_at           timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE seat_members (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id       text NOT NULL REFERENCES app_orgs(id),
    member_id    text NOT NULL,
    member_role  text NOT NULL CHECK (member_role IN ('admin','member')),
    status       text NOT NULL CHECK (status IN ('active','removed')),
    added_by     text NOT NULL REFERENCES app_actors(id),
    added_at     timestamptz NOT NULL DEFAULT now(),
    removed_at   timestamptz,
    CHECK ((status = 'active' AND removed_at IS NULL) OR (status = 'removed' AND removed_at IS NOT NULL)),
    CHECK (member_id <> '' AND length(member_id) <= 128)
);
CREATE UNIQUE INDEX uq_seat_active_member ON seat_members(org_id, member_id) WHERE status = 'active';
CREATE INDEX ix_seat_org ON seat_members(org_id, status);

CREATE TABLE storage_objects (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id       text NOT NULL REFERENCES app_orgs(id),
    object_key   text NOT NULL,
    size_bytes   bigint NOT NULL CHECK (size_bytes > 0),
    status       text NOT NULL DEFAULT 'active' CHECK (status IN ('active','released')),
    uploaded_by  text NOT NULL REFERENCES app_actors(id),
    created_at   timestamptz NOT NULL DEFAULT now(),
    released_at  timestamptz,
    CHECK ((status = 'active' AND released_at IS NULL) OR (status = 'released' AND released_at IS NOT NULL)),
    UNIQUE (org_id, object_key)
);

-- One window per (org, AI feature, period start). The service upserts it with
-- the plan limit and locks it FOR UPDATE before consuming.
CREATE TABLE ai_usage_windows (
    id            bigserial PRIMARY KEY,
    org_id        text NOT NULL REFERENCES app_orgs(id),
    feature       text NOT NULL,
    period_start  timestamptz NOT NULL,
    period_end    timestamptz NOT NULL,
    limit_units   integer NOT NULL CHECK (limit_units >= 0),
    used_units    integer NOT NULL DEFAULT 0 CHECK (used_units >= 0 AND used_units <= limit_units),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (org_id, feature, period_start),
    CHECK (period_end > period_start)
);

-- Each AI consumption is a ledger row keyed by idempotency key so a retry or
-- replay of the same operation never deducts twice.
CREATE TABLE ai_usage_charges (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id           text NOT NULL REFERENCES app_orgs(id),
    feature          text NOT NULL,
    window_id        bigint NOT NULL REFERENCES ai_usage_windows(id),
    units            integer NOT NULL CHECK (units > 0),
    idempotency_key  text NOT NULL,
    created_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (org_id, idempotency_key)
);

-- ---------------------------------------------------------------------------
-- Debt tracking (track-and-remind only; no transfer/wallet/escrow/custody)
-- States: pending_confirmation -> confirmed
--         pending_confirmation -> payment_pending (rejected with reason)
--         payment_pending -> pending_confirmation (resubmission)
--         pending_confirmation -> cancelled (creditor only, before proof)
--         confirmed -> disputed? -> NOT implemented: confirmed is terminal
-- ---------------------------------------------------------------------------
CREATE TABLE debts (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    creditor_org_id  text NOT NULL REFERENCES app_orgs(id),
    debtor_org_id    text NOT NULL REFERENCES app_orgs(id),
    created_by       text NOT NULL REFERENCES app_actors(id),
    amount_minor     bigint NOT NULL CHECK (amount_minor > 0),
    currency         char(3) NOT NULL DEFAULT 'VND' CHECK (currency = 'VND'),
    description      text NOT NULL CHECK (length(description) > 0),
    due_date         date NOT NULL,
    status           text NOT NULL DEFAULT 'payment_pending'
                     CHECK (status IN ('payment_pending','pending_confirmation','confirmed','cancelled')),
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    confirmed_at     timestamptz,
    CHECK (creditor_org_id <> debtor_org_id),
    CHECK (status <> 'confirmed' OR confirmed_at IS NOT NULL)
);
CREATE INDEX ix_debts_creditor ON debts(creditor_org_id, status);
CREATE INDEX ix_debts_debtor ON debts(debtor_org_id, status);
-- The creditor must be an org actor of the creditor org with an authorized role.
CREATE TABLE debt_parties (
    debt_id   uuid NOT NULL REFERENCES debts(id),
    org_id    text NOT NULL REFERENCES app_orgs(id),
    side      text NOT NULL CHECK (side IN ('creditor','debtor')),
    PRIMARY KEY (debt_id, org_id)
);

-- Synthetic proof metadata only. No file bytes are stored in the database;
-- proof_ref points to a synthetic placeholder identifier.
CREATE TABLE debt_proofs (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    debt_id        uuid NOT NULL REFERENCES debts(id),
    submitted_by   text NOT NULL REFERENCES app_actors(id),
    proof_ref      text NOT NULL CHECK (proof_ref ~ '^synthetic:[A-Za-z0-9_-]{1,64}$'),
    note           text NOT NULL DEFAULT '',
    status         text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','accepted','rejected')),
    submitted_at   timestamptz NOT NULL DEFAULT now(),
    decided_by     text REFERENCES app_actors(id),
    decided_at     timestamptz,
    decision_reason text,
    CHECK (status = 'pending' OR (decided_by IS NOT NULL AND decided_at IS NOT NULL)),
    CHECK (status <> 'rejected' OR (decision_reason IS NOT NULL AND length(decision_reason) > 0))
);
CREATE INDEX ix_debt_proofs_debt ON debt_proofs(debt_id, submitted_at);
-- At most one proof awaiting a creditor decision per debt.
CREATE UNIQUE INDEX uq_debt_proof_one_pending ON debt_proofs(debt_id) WHERE status = 'pending';

CREATE TABLE debt_history (
    id          bigserial PRIMARY KEY,
    debt_id     uuid NOT NULL REFERENCES debts(id),
    actor_id    text NOT NULL REFERENCES app_actors(id),
    actor_org_id text NOT NULL REFERENCES app_orgs(id),
    action      text NOT NULL CHECK (action IN ('created','proof_submitted','confirmed','rejected','resubmitted','cancelled')),
    from_status text NOT NULL,
    to_status   text NOT NULL,
    proof_id    uuid REFERENCES debt_proofs(id),
    reason      text,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- C05 reminder substitute: rows represent scheduled reminders. Confirmation
-- sets stopped_at on all open reminders; the (test) dispatcher will skip them.
CREATE TABLE debt_reminders (
    id            bigserial PRIMARY KEY,
    debt_id       uuid NOT NULL REFERENCES debts(id),
    kind          text NOT NULL CHECK (kind IN ('due_soon','due_today','overdue')),
    scheduled_for date NOT NULL,
    status        text NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled','stopped','sent')),
    stopped_at    timestamptz,
    created_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (debt_id, kind, scheduled_for),
    CHECK ((status = 'stopped' AND stopped_at IS NOT NULL) OR (status IN ('scheduled','sent') AND stopped_at IS NULL))
);

-- Append-only audit log for cross-cutting traceability.
CREATE TABLE audit_log (
    id          bigserial PRIMARY KEY,
    org_id      text NOT NULL,
    actor_id    text NOT NULL,
    action      text NOT NULL,
    entity_type text NOT NULL,
    entity_id   text NOT NULL,
    detail      jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at  timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE subscriptions
    ADD CONSTRAINT fk_sub_activated_by_payment
    FOREIGN KEY (activated_by_payment_id) REFERENCES payments(id);

INSERT INTO schema_migrations(version) VALUES ('001_init');

COMMIT;
