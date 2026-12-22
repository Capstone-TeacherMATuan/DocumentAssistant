"""Checkout, provider callbacks, refunds, invoices, revenue and reconciliation.

Only the LOCAL MOCK provider executes here. See providers.py.
"""

from __future__ import annotations

import os
import hashlib
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import psycopg2.errors

from . import db
from .common import (
    FINANCE_ROLES,
    audit,
    as_uuid,
    expire_org_subscriptions_in_tx,
    get_actor,
    get_plan,
    is_org_admin,
    noop_fault,
    plan_rank,
    resolve_now,
    to_dict,
)
from .errors import (
    AccessDeniedError,
    C03Error,
    CallbackRejected,
    DuplicateError,
    InvalidStateError,
    NotFoundError,
    SignatureError,
    ValidationError,
)
from .providers import (
    MOCK_PROVIDER,
    build_mock_callback,
    get_provider,
    parse_iso,
    payload_digest,
    validate_callback_shape,
)

TXN_REF_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
ORDER_REF_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
FUTURE_SKEW_SECONDS = 60
MAX_BILLING_PERIODS = 12


def payment_ttl_minutes() -> int:
    return int(os.environ.get("C03_PAYMENT_TTL_MINUTES", "15"))


def replay_window_seconds() -> int:
    return int(os.environ.get("C03_REPLAY_WINDOW_SECONDS", "300"))


def _constraint_name(exc: Exception) -> str:
    diag = getattr(exc, "diag", None)
    return getattr(diag, "constraint_name", None) or ""


def _checkout_view(payment: dict, replayed: bool = False) -> dict:
    view = to_dict(payment)
    view.pop("idempotency_key", None)
    saved_url = view.pop("gateway_url", None)
    view["mock_only"] = view["provider"] == MOCK_PROVIDER
    view["checkout_url"] = f"mock://checkout/{view['provider_order_ref']}" if view["mock_only"] else saved_url
    view["replayed"] = replayed
    return view


def _plan_row(cur, code: str) -> dict:
    cur.execute("SELECT * FROM plans WHERE code=%s", (code,))
    row = cur.fetchone()
    return dict(row) if row else {}


def _insert_sub_event(cur, sub_id, from_status, to_status, reason, actor_id, now):
    cur.execute(
        "INSERT INTO subscription_events(subscription_id, from_status, to_status, reason, actor_id, created_at) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        (sub_id, from_status, to_status, reason, actor_id, now),
    )


# ---------------------------------------------------------------------------
# Checkout
# ---------------------------------------------------------------------------

def create_checkout(
    actor_id: str,
    plan_code: str,
    purpose: str = "purchase",
    *,
    provider_name: str = MOCK_PROVIDER,
    billing_periods: int = 1,
    idempotency_key: str | None = None,
    offer_code: str | None = None,
    subscription_id: str | None = None,
    now: datetime | None = None,
    _fault: Callable[[str], None] | None = None,
    _sandbox_amount: int | None = None,
) -> dict:
    now = resolve_now(now)
    provider = get_provider(provider_name)
    _fault = _fault or noop_fault
    if idempotency_key is not None:
        if not isinstance(idempotency_key, str) or not (1 <= len(idempotency_key) <= 128):
            raise ValidationError("idempotency_key must be 1..128 chars", code="invalid_idempotency_key")
    if purpose not in ("purchase", "renewal", "upgrade"):
        raise ValidationError("purpose must be purchase, renewal or upgrade", code="invalid_purpose")
    if isinstance(billing_periods, bool) or not isinstance(billing_periods, int) or not (1 <= billing_periods <= MAX_BILLING_PERIODS):
        raise ValidationError(f"billing_periods must be 1..{MAX_BILLING_PERIODS}", code="invalid_billing_periods")
    if _sandbox_amount is not None and (
        type(_sandbox_amount) is not int or not 1 <= _sandbox_amount <= 100_000_000
        or os.getenv("PAYMENT_ENV") != "sandbox" or provider_name == MOCK_PROVIDER
        or purpose != "purchase" or offer_code is not None or billing_periods != 1
    ):
        raise ValidationError("invalid sandbox checkout amount", code="invalid_sandbox_amount")

    def op(cur):
        actor = get_actor(cur, actor_id)
        if not (actor["role"] in FINANCE_ROLES or is_org_admin(actor)):
            raise AccessDeniedError(
                "only an organization owner/admin/finance actor may purchase, renew or upgrade",
                code="finance_role_required",
            )
        org_id = actor["org_id"]
        if _sandbox_amount is not None and not (actor_id == org_id and actor_id.startswith("sandbox_")):
            raise AccessDeniedError("sandbox checkout requires an isolated test organization", code="sandbox_org_required")
        if idempotency_key is not None:
            cur.execute(
                "SELECT * FROM payments WHERE org_id=%s AND idempotency_key=%s",
                (org_id, idempotency_key),
            )
            existing = cur.fetchone()
            if existing is not None:
                if existing["provider"] != provider_name:
                    raise DuplicateError("idempotency key belongs to another provider")
                return _checkout_view(existing, replayed=True)

        plan = get_plan(cur, plan_code)
        expire_org_subscriptions_in_tx(cur, org_id, now)
        key = idempotency_key or f"auto-{uuid.uuid4()}"
        sub_id = None
        unit = int(plan["price_minor"])
        if purpose == "purchase":
            if subscription_id is not None:
                raise ValidationError("purchase must not specify subscription_id", code="invalid_subscription")
            cur.execute("SELECT 1 FROM subscriptions WHERE org_id=%s AND status='active'", (org_id,))
            if cur.fetchone():
                raise InvalidStateError("organization already has an active subscription", code="already_subscribed")
            cur.execute("SELECT 1 FROM subscriptions WHERE org_id=%s AND status='pending_payment'", (org_id,))
            if cur.fetchone():
                raise InvalidStateError("a checkout is already pending for this organization", code="checkout_in_progress")
            cur.execute(
                "INSERT INTO subscriptions(org_id, plan_code, status, created_at, updated_at) "
                "VALUES (%s,%s,'pending_payment',%s,%s) RETURNING *",
                (org_id, plan_code, now, now),
            )
            sub = dict(cur.fetchone())
            sub_id = sub["id"]
            _insert_sub_event(cur, sub_id, None, "pending_payment", "checkout_created", actor_id, now)
            description = f"{plan['name']} subscription, {billing_periods} x {plan['duration_days']} days"
        elif purpose == "renewal":
            sub = _lock_org_subscription(cur, org_id, subscription_id)
            if sub["status"] not in ("active", "expired"):
                raise InvalidStateError(
                    f"cannot renew a subscription in status {sub['status']}", code="invalid_subscription_state"
                )
            if plan_code != sub["plan_code"]:
                raise ValidationError(
                    "renewal must use the current plan; use upgrade to change plan", code="plan_mismatch"
                )
            sub_id = sub["id"]
            description = f"Renewal {plan['name']}, {billing_periods} x {plan['duration_days']} days"
        else:  # upgrade
            sub = _lock_org_subscription(cur, org_id, subscription_id)
            if sub["status"] != "active":
                raise InvalidStateError(
                    f"cannot upgrade a subscription in status {sub['status']}", code="invalid_subscription_state"
                )
            if sub["term_end"] <= now:
                raise InvalidStateError("subscription term has ended", code="subscription_expired")
            old_plan = _plan_row(cur, sub["plan_code"])
            if plan_rank(plan) <= plan_rank(old_plan):
                raise ValidationError(
                    "upgrade must target a higher plan (extended tier or higher price)", code="not_an_upgrade"
                )
            sub_id = sub["id"]
            description = (
                f"Upgrade from {old_plan['name']} to {plan['name']}: immediate plan switch, "
                f"new {plan['duration_days']}-day term from confirmation, no proration"
            )

        amount = unit * billing_periods if _sandbox_amount is None else _sandbox_amount
        if offer_code is not None:
            cur.execute("SELECT * FROM offers WHERE code=%s", (offer_code,))
            offer = cur.fetchone()
            if offer is None or offer["plan_code"] != plan_code:
                raise ValidationError("offer is unknown or not applicable to this plan", code="offer_not_applicable")
            if not (offer["valid_from"] <= now < offer["valid_until"]):
                raise ValidationError("offer is not valid at this time", code="offer_not_active")
            if purpose != "purchase":
                raise ValidationError("time-bound offers apply to purchase checkouts only", code="offer_not_applicable")
            amount = amount - int(offer["discount_minor"])
            if amount <= 0:
                raise ValidationError("offer discount exceeds order amount", code="offer_discount_too_large")

        payment_id = uuid.uuid4()
        order_ref = (f"MOCK-ORD-{payment_id.hex[:20].upper()}" if provider_name == MOCK_PROVIDER
                     else provider.reference(payment_id, now))
        cur.execute(
            "INSERT INTO payments (id, org_id, subscription_id, purpose, plan_code, billing_periods, amount_minor, "
            "currency, description, status, provider, provider_order_ref, offer_code, idempotency_key, created_by, "
            "expires_at, created_at, updated_at, provider_merchant) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,'VND',%s,'pending',%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
            (
                payment_id, org_id, sub_id, purpose, plan_code, billing_periods, amount, description,
                provider_name, order_ref, offer_code, key, actor_id,
                now + timedelta(minutes=payment_ttl_minutes()), now, now, getattr(provider, "merchant", None),
            ),
        )
        payment = dict(cur.fetchone())
        _fault("after_payment_insert")
        audit(cur, org_id, actor_id, "checkout_created", "payment", payment["id"], {
            "purpose": purpose, "plan_code": plan_code, "amount_minor": amount, "offer_code": offer_code,
        })
        view = _checkout_view(payment, replayed=False)
        view["provider_order_ref_checkout"] = order_ref
        return view

    def finish(view):
        if view["provider"] != provider_name:
            raise DuplicateError("idempotency key belongs to another provider")
        if provider_name == MOCK_PROVIDER or view["status"] != "pending":
            return view
        from .mailbox_client import register_order

        def provision(cur):
            cur.execute("SELECT * FROM payments WHERE id=%s FOR UPDATE", (view["id"],))
            order = dict(cur.fetchone())
            if order["status"] == "pending" and not order["gateway_url"]:
                if order["expires_at"] <= resolve_now(None):
                    raise InvalidStateError("checkout has expired", code="payment_expired")
                if order["provider_merchant"] != provider.merchant:
                    raise InvalidStateError("merchant configuration changed", code="merchant_mismatch")
                order["callback_url"] = register_order(order)
                url = provider.create_payment(order)
                cur.execute("UPDATE payments SET gateway_url=%s WHERE id=%s RETURNING *", (url, order["id"]))
                order = dict(cur.fetchone())
            return _checkout_view(order, replayed=view["replayed"])
        return db.run_tx(provision, max_attempts=1)

    try:
        view = db.run_tx(op)
    except psycopg2.errors.UniqueViolation as exc:
        name = _constraint_name(exc)
        if "idempotency_key" in name and idempotency_key is not None:
            view = _checkout_by_idempotency_key(actor_id, idempotency_key)
        elif "one_pending_per_org" in name:
            # A concurrent request with the SAME idempotency key may have committed first:
            # the pending-subscription unique index fires before the payment insert, so re-check
            # for the existing payment and replay it instead of reporting a conflict.
            if idempotency_key is not None:
                try:
                    return finish(_checkout_by_idempotency_key(actor_id, idempotency_key))
                except InvalidStateError:
                    pass
            raise InvalidStateError("a checkout is already pending for this organization", code="checkout_in_progress") from exc
        elif "one_active_per_org" in name:
            raise InvalidStateError("organization already has an active subscription", code="already_subscribed") from exc
        else:
            raise
    return finish(view)


def _checkout_by_idempotency_key(actor_id: str, idempotency_key: str) -> dict:
    def replay(cur):
        actor = get_actor(cur, actor_id)
        cur.execute(
            "SELECT * FROM payments WHERE org_id=%s AND idempotency_key=%s",
            (actor["org_id"], idempotency_key),
        )
        row = cur.fetchone()
        if row is None:
            raise InvalidStateError("concurrent checkout conflict", code="checkout_conflict")
        return _checkout_view(row, replayed=True)
    return db.run_tx(replay)


def _lock_org_subscription(cur, org_id: str, subscription_id: Any) -> dict:
    if subscription_id is None:
        raise ValidationError("subscription_id is required", code="invalid_subscription")
    sid = as_uuid(subscription_id, "subscription_id")
    cur.execute("SELECT * FROM subscriptions WHERE id=%s AND org_id=%s FOR UPDATE", (sid, org_id))
    row = cur.fetchone()
    if row is None:
        raise NotFoundError("subscription not found for this organization", code="subscription_not_found")
    return dict(row)


# ---------------------------------------------------------------------------
# Provider callbacks
# ---------------------------------------------------------------------------

def _audit_signature_invalid(provider_name: str, payload: Any, digest: str) -> None:
    event_id = payload.get("event_id") if isinstance(payload, dict) else None
    event_id = str(event_id)[:128] if event_id is not None else "unknown"
    try:
        def op(cur):
            cur.execute(
                "INSERT INTO audit_log(org_id, actor_id, action, entity_type, entity_id, detail) "
                "VALUES ('system', %s, 'webhook_signature_invalid', 'provider_event', %s, %s::jsonb)",
                (f"provider:{provider_name}", event_id,
                 db.psycopg2.extras.Json({"payload_digest": digest, "provider": provider_name})),
            )
        db.run_tx(op)
    except Exception:
        pass


def _record_rejected_event(provider_name: str, norm: dict, digest: str, reason: str) -> None:
    try:
        def op(cur):
            cur.execute(
                "INSERT INTO provider_events (provider, provider_event_id, provider_txn_ref, signature_valid, "
                "event_timestamp, outcome, reject_reason, payload_digest) "
                "VALUES (%s,%s,%s,true,%s,'rejected',%s,%s) ON CONFLICT (provider, provider_event_id) DO NOTHING",
                (provider_name, norm["event_id"], norm["txn_ref"], norm["event_time"], reason, digest),
            )
        db.run_tx(op)
    except Exception:
        pass


def _check_ai_windows_fit(cur, org_id: str, new_limits: dict) -> None:
    for feature, limit in new_limits.items():
        cur.execute(
            "SELECT 1 FROM ai_usage_windows WHERE org_id=%s AND feature=%s AND used_units > %s LIMIT 1",
            (org_id, feature, int(limit)),
        )
        if cur.fetchone():
            raise CallbackRejected("entitlement_conflict")


def _update_ai_window_limits(cur, org_id: str, new_limits: dict) -> None:
    for feature, limit in new_limits.items():
        cur.execute(
            "UPDATE ai_usage_windows SET limit_units=%s, updated_at=now() "
            "WHERE org_id=%s AND feature=%s AND limit_units <> %s",
            (int(limit), org_id, feature, int(limit)),
        )


def _apply_purchase(cur, payment: dict, plan: dict, now: datetime, _fault) -> str:
    cur.execute("SELECT * FROM subscriptions WHERE id=%s FOR UPDATE", (payment["subscription_id"],))
    sub = cur.fetchone()
    if (
        sub is None
        or sub["status"] != "pending_payment"
        or sub["org_id"] != payment["org_id"]
        or sub["plan_code"] != payment["plan_code"]
    ):
        raise CallbackRejected("invalid_subscription_state")
    term_end = now + timedelta(days=int(plan["duration_days"]) * int(payment["billing_periods"]))
    cur.execute(
        "UPDATE subscriptions SET status='active', term_start=%s, term_end=%s, activated_by_payment_id=%s, "
        "updated_at=%s WHERE id=%s AND status='pending_payment'",
        (now, term_end, payment["id"], now, sub["id"]),
    )
    if cur.rowcount != 1:
        raise CallbackRejected("invalid_subscription_state")
    _insert_sub_event(cur, sub["id"], "pending_payment", "active", "payment_confirmed", None, now)
    _fault("after_subscription_activated")

    cur.execute("SELECT * FROM org_entitlements WHERE org_id=%s FOR UPDATE", (payment["org_id"],))
    ent = cur.fetchone()
    if ent is not None:
        if ent["seats_used"] > plan["seat_limit"] or ent["storage_used_bytes"] > plan["storage_limit_bytes"]:
            raise CallbackRejected("entitlement_conflict")
        _check_ai_windows_fit(cur, payment["org_id"], plan["ai_limits"])
        cur.execute(
            "UPDATE org_entitlements SET subscription_id=%s, plan_code=%s, seat_limit=%s, storage_limit_bytes=%s, "
            "restricted_features=%s::jsonb, ai_limits=%s::jsonb, updated_at=%s WHERE org_id=%s",
            (sub["id"], plan["code"], plan["seat_limit"], plan["storage_limit_bytes"],
             db.psycopg2.extras.Json(plan["restricted_features"]), db.psycopg2.extras.Json(plan["ai_limits"]),
             now, payment["org_id"]),
        )
        _update_ai_window_limits(cur, payment["org_id"], plan["ai_limits"])
    else:
        cur.execute(
            "INSERT INTO org_entitlements (org_id, subscription_id, plan_code, seat_limit, storage_limit_bytes, "
            "restricted_features, ai_limits, updated_at) VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s)",
            (payment["org_id"], sub["id"], plan["code"], plan["seat_limit"], plan["storage_limit_bytes"],
             db.psycopg2.extras.Json(plan["restricted_features"]), db.psycopg2.extras.Json(plan["ai_limits"]), now),
        )
    _fault("after_entitlement_created")
    return str(sub["id"])


def _apply_renewal(cur, payment: dict, plan: dict, now: datetime, _fault) -> str:
    cur.execute("SELECT * FROM subscriptions WHERE id=%s FOR UPDATE", (payment["subscription_id"],))
    sub = cur.fetchone()
    if (
        sub is None
        or sub["org_id"] != payment["org_id"]
        or sub["plan_code"] != payment["plan_code"]
        or sub["status"] not in ("active", "expired")
    ):
        raise CallbackRejected("invalid_subscription_state")
    delta = timedelta(days=int(plan["duration_days"]) * int(payment["billing_periods"]))
    if sub["status"] == "active":
        new_end = max(sub["term_end"], now) + delta
        cur.execute("UPDATE subscriptions SET term_end=%s, updated_at=%s WHERE id=%s", (new_end, now, sub["id"]))
        _insert_sub_event(cur, sub["id"], "active", "active", "renewal_applied", None, now)
    else:  # expired -> reactivate at confirmation time
        cur.execute(
            "UPDATE subscriptions SET status='active', term_start=%s, term_end=%s, activated_by_payment_id=%s, "
            "updated_at=%s WHERE id=%s AND status='expired'",
            (now, now + delta, payment["id"], now, sub["id"]),
        )
        if cur.rowcount != 1:
            raise CallbackRejected("invalid_subscription_state")
        _insert_sub_event(cur, sub["id"], "expired", "active", "renewal_reactivated", None, now)
    _fault("after_renewal_applied")

    cur.execute("SELECT * FROM org_entitlements WHERE org_id=%s FOR UPDATE", (payment["org_id"],))
    ent = cur.fetchone()
    if ent is None:
        raise CallbackRejected("entitlement_missing")
    if ent["seats_used"] > plan["seat_limit"] or ent["storage_used_bytes"] > plan["storage_limit_bytes"]:
        raise CallbackRejected("entitlement_conflict")
    _check_ai_windows_fit(cur, payment["org_id"], plan["ai_limits"])
    cur.execute(
        "UPDATE org_entitlements SET subscription_id=%s, plan_code=%s, seat_limit=%s, storage_limit_bytes=%s, "
        "restricted_features=%s::jsonb, ai_limits=%s::jsonb, updated_at=%s WHERE org_id=%s",
        (sub["id"], plan["code"], plan["seat_limit"], plan["storage_limit_bytes"],
         db.psycopg2.extras.Json(plan["restricted_features"]), db.psycopg2.extras.Json(plan["ai_limits"]),
         now, payment["org_id"]),
    )
    _update_ai_window_limits(cur, payment["org_id"], plan["ai_limits"])
    return str(sub["id"])


def _apply_upgrade(cur, payment: dict, new_plan: dict, now: datetime, _fault) -> str:
    cur.execute("SELECT * FROM subscriptions WHERE id=%s FOR UPDATE", (payment["subscription_id"],))
    old = cur.fetchone()
    if old is None or old["org_id"] != payment["org_id"] or old["status"] != "active":
        raise CallbackRejected("invalid_subscription_state")
    if old["term_end"] <= now:
        raise CallbackRejected("subscription_expired")
    old_plan = _plan_row(cur, old["plan_code"])
    if not old_plan or plan_rank(new_plan) <= plan_rank(old_plan):
        raise CallbackRejected("not_an_upgrade")
    cur.execute("SELECT * FROM org_entitlements WHERE org_id=%s FOR UPDATE", (payment["org_id"],))
    ent = cur.fetchone()
    if ent is None:
        raise CallbackRejected("entitlement_missing")
    if ent["seats_used"] > new_plan["seat_limit"] or ent["storage_used_bytes"] > new_plan["storage_limit_bytes"]:
        raise CallbackRejected("entitlement_conflict")
    _check_ai_windows_fit(cur, payment["org_id"], new_plan["ai_limits"])

    new_id = uuid.uuid4()
    cur.execute(
        "INSERT INTO subscriptions(id, org_id, plan_code, status, created_at, updated_at) "
        "VALUES (%s,%s,%s,'pending_payment',%s,%s)",
        (new_id, payment["org_id"], new_plan["code"], now, now),
    )
    cur.execute(
        "UPDATE subscriptions SET status='superseded', superseded_by=%s, updated_at=%s WHERE id=%s AND status='active'",
        (new_id, now, old["id"]),
    )
    if cur.rowcount != 1:
        raise CallbackRejected("invalid_subscription_state")
    term_end = now + timedelta(days=int(new_plan["duration_days"]))
    cur.execute(
        "UPDATE subscriptions SET status='active', term_start=%s, term_end=%s, activated_by_payment_id=%s WHERE id=%s",
        (now, term_end, payment["id"], new_id),
    )
    _insert_sub_event(cur, old["id"], "active", "superseded", "upgrade_confirmed", None, now)
    _insert_sub_event(cur, new_id, "pending_payment", "active", "upgrade_activated", None, now)
    cur.execute(
        "UPDATE org_entitlements SET subscription_id=%s, plan_code=%s, seat_limit=%s, storage_limit_bytes=%s, "
        "restricted_features=%s::jsonb, ai_limits=%s::jsonb, updated_at=%s WHERE org_id=%s",
        (new_id, new_plan["code"], new_plan["seat_limit"], new_plan["storage_limit_bytes"],
         db.psycopg2.extras.Json(new_plan["restricted_features"]), db.psycopg2.extras.Json(new_plan["ai_limits"]),
         now, payment["org_id"]),
    )
    _update_ai_window_limits(cur, payment["org_id"], new_plan["ai_limits"])
    _fault("after_upgrade_applied")
    return str(new_id)


def _apply_callback(cur, provider_name: str, norm: dict, now: datetime, _fault) -> dict:
    window = replay_window_seconds()
    if provider_name == MOCK_PROVIDER and now - norm["event_time"] > timedelta(seconds=window):
        raise CallbackRejected("stale_event")
    if norm["event_time"] - now > timedelta(seconds=FUTURE_SKEW_SECONDS):
        raise CallbackRejected("stale_event")
    if not TXN_REF_RE.match(norm["txn_ref"]):
        raise CallbackRejected("invalid_txn_ref")
    if not ORDER_REF_RE.match(norm["order_ref"]):
        raise CallbackRejected("unknown_order")

    cur.execute(
        "SELECT * FROM payments WHERE provider=%s AND provider_order_ref=%s FOR UPDATE",
        (provider_name, norm["order_ref"]),
    )
    row = cur.fetchone()
    if row is None:
        raise CallbackRejected("unknown_order")
    payment = dict(row)
    if provider_name != MOCK_PROVIDER and payment["provider_merchant"] != norm["merchant"]:
        raise CallbackRejected("merchant_mismatch")
    if payment["currency"] != norm["currency"]:
        raise CallbackRejected("currency_mismatch")
    if int(payment["amount_minor"]) != int(norm["amount_minor"]):
        raise CallbackRejected("amount_mismatch")
    if payment["status"] != "pending":
        if payment["status"] == "confirmed":
            raise CallbackRejected("duplicate_payment")
        raise CallbackRejected("invalid_payment_state")
    # A terminal failure can be learned after the checkout expires.
    if (provider_name == MOCK_PROVIDER or norm["status"] == "succeeded") and (
        payment["expires_at"] <= (now if provider_name == MOCK_PROVIDER else norm["paid_at"])
    ):
        raise CallbackRejected("payment_expired")

    if norm["status"] in ("failed", "cancelled", "expired"):
        status = "expired" if norm["status"] == "expired" else "failed"
        cur.execute("UPDATE payments SET status=%s, updated_at=%s WHERE id=%s", (status, now, payment["id"]))
        if payment["purpose"] == "purchase":
            cur.execute(
                "UPDATE subscriptions SET status='cancelled', updated_at=%s "
                "WHERE id=%s AND status='pending_payment' RETURNING id",
                (now, payment["subscription_id"]),
            )
            cancelled = cur.fetchone()
            if cancelled:
                _insert_sub_event(cur, cancelled["id"], "pending_payment", "cancelled", "payment_failed", None, now)
        _fault("after_payment_failed")
        return {"payment_id": str(payment["id"]), "payment_status": status, "subscription_id": None}

    plan = _plan_row(cur, payment["plan_code"])
    if not plan:
        raise CallbackRejected("plan_unavailable")

    cur.execute(
        "INSERT INTO payment_confirmations (payment_id, provider, provider_txn_ref, confirmed_amount_minor, currency, "
        "paid_at, raw_payload_digest, signature_verified, confirmed_at) VALUES (%s,%s,%s,%s,%s,%s,%s,true,%s)",
        (payment["id"], provider_name, norm["txn_ref"], norm["amount_minor"], norm["currency"],
         norm["paid_at"], payload_digest(norm_payload(norm)), now),
    )
    cur.execute(
        "UPDATE payments SET status='confirmed', confirmed_at=%s, updated_at=%s WHERE id=%s AND status='pending'",
        (now, now, payment["id"]),
    )
    if cur.rowcount != 1:
        raise CallbackRejected("invalid_payment_state")
    cur.execute(
        "INSERT INTO revenue_entries (org_id, payment_id, kind, amount_minor, currency, occurred_at) "
        "VALUES (%s,%s,'confirmed',%s,%s,%s)",
        (payment["org_id"], payment["id"], norm["amount_minor"], norm["currency"], now),
    )
    _fault("after_payment_confirmed")

    if payment["purpose"] == "purchase":
        sub_id = _apply_purchase(cur, payment, plan, now, _fault)
    elif payment["purpose"] == "renewal":
        sub_id = _apply_renewal(cur, payment, plan, now, _fault)
    else:
        sub_id = _apply_upgrade(cur, payment, plan, now, _fault)
    _fault("after_subscription_applied")
    return {
        "payment_id": str(payment["id"]),
        "payment_status": "confirmed",
        "subscription_id": sub_id,
        "purpose": payment["purpose"],
        "plan_code": payment["plan_code"],
        "amount_minor": int(norm["amount_minor"]),
        "currency": norm["currency"],
        "org_id": payment["org_id"],
    }


def norm_payload(norm: dict) -> dict:
    """Stable representation of normalised callback fields for digesting."""
    return {
        "provider": norm["provider"],
        "event_id": norm["event_id"],
        "order_ref": norm["order_ref"],
        "txn_ref": norm["txn_ref"],
        "amount_minor": norm["amount_minor"],
        "currency": norm["currency"],
        "status": norm["status"],
        "paid_at": norm["paid_at"].isoformat(),
        "event_time": norm["event_time"].isoformat(),
    }


def handle_provider_callback(
    provider_name: str,
    payload: dict,
    *,
    now: datetime | None = None,
    _fault: Callable[[str], None] | None = None,
) -> dict:
    """Authenticate and apply a provider callback exactly once.

    Returns {"outcome": "applied"|"duplicate", ...}.
    Raises SignatureError (bad signature, no event recorded), ValidationError
    (malformed payload), or CallbackRejected (authenticated but refused; the
    rejection reason is recorded in provider_events and nothing else changes).
    """
    now = resolve_now(now)
    _fault = _fault or noop_fault
    provider = get_provider(provider_name)
    if provider.name != MOCK_PROVIDER:
        if os.getenv("PAYMENT_ENV") != "sandbox":
            provider.verify_callback_signature(payload)
        raise ValidationError("sandbox events must be delivered via Mailbox", code="mailbox_required")
    validate_callback_shape(payload)
    if payload["provider"] != provider_name:
        raise ValidationError("payload provider does not match endpoint provider", code="provider_mismatch")
    digest = payload_digest(payload)
    if not provider.verify_callback_signature(payload):
        _audit_signature_invalid(provider_name, payload, digest)
        raise SignatureError("invalid callback signature")
    norm = provider.normalize_callback(payload)
    return _ingest_normalized(provider_name,norm,digest,now,_fault)


def apply_sandbox_event(provider_name, norm, source_digest):
    provider = get_provider(provider_name)
    if norm["status"] not in ("succeeded","failed","cancelled","expired"):
        return {"outcome":"no_change","status":norm["status"]}
    if norm["status"]=="succeeded" and norm["txn_ref"] in ("0","None",""):
        raise CallbackRejected("missing_transaction_id")
    identity = "|".join(str(norm[key]) for key in ("order_ref","txn_ref","status","amount_minor"))
    norm = dict(norm, merchant=provider.merchant, event_id="sandbox-"+hashlib.sha256(identity.encode()).hexdigest())
    return _ingest_normalized(provider_name,norm,source_digest,resolve_now(None),noop_fault)


def _ingest_normalized(provider_name, norm, digest, now, _fault):
    conn = db.connect()
    try:
        with db.cursor(conn) as cur:
            cur.execute(
                "INSERT INTO provider_events (provider, provider_event_id, signature_valid, event_timestamp, outcome, "
                "payload_digest) VALUES (%s,%s,true,%s,'rejected',%s) "
                "ON CONFLICT (provider, provider_event_id) DO NOTHING RETURNING id",
                (provider_name, norm["event_id"], norm["event_time"], digest),
            )
            ev = cur.fetchone()
            if ev is None and provider_name != MOCK_PROVIDER:
                cur.execute(
                    """SELECT id, outcome, reject_reason FROM provider_events
                       WHERE provider=%s AND provider_event_id=%s FOR UPDATE""",
                    (provider_name, norm["event_id"]),
                )
                prior = cur.fetchone()
                if prior and prior["outcome"] == "rejected":
                    reason = prior["reject_reason"]
                    # Recover failures rejected by the former expiry rule.
                    if reason == "payment_expired" and norm["status"] in ("failed", "cancelled", "expired"):
                        ev = prior
                    elif reason not in (None, "duplicate_payment"):
                        raise CallbackRejected(reason)
            if ev is None:
                conn.rollback()
                return {"outcome": "duplicate", "event_id": norm["event_id"]}
            event_row_id = ev["id"]
            try:
                result = _apply_callback(cur, provider_name, norm, now, _fault)
            except CallbackRejected:
                conn.rollback()
                raise
            except psycopg2.errors.UniqueViolation as exc:
                conn.rollback()
                name = _constraint_name(exc)
                if "provider_txn_ref" in name:
                    raise CallbackRejected("txn_ref_conflict")
                raise CallbackRejected("subscription_conflict")
            except psycopg2.errors.CheckViolation:
                conn.rollback()
                raise CallbackRejected("entitlement_conflict")
            cur.execute(
                "UPDATE provider_events SET outcome='applied', reject_reason=NULL, "
                "payment_id=%s, provider_txn_ref=%s, payload_digest=%s WHERE id=%s",
                (result.get("payment_id"), norm["txn_ref"], digest, event_row_id),
            )
            conn.commit()
            result["outcome"] = "applied"
            result["event_id"] = norm["event_id"]
            return result
    except CallbackRejected as rej:
        _record_rejected_event(provider_name, norm, digest, rej.reason)
        raise
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Expiry of stale pending payments
# ---------------------------------------------------------------------------

def expire_stale_payments(now: datetime | None = None, *, org_id: str | None = None) -> dict:
    now = resolve_now(now)

    def op(cur):
        cur.execute(
            "UPDATE payments SET status='expired', updated_at=%s WHERE status='pending' AND expires_at <= %s "
            "AND (%s IS NULL OR org_id=%s) RETURNING id, org_id, subscription_id, purpose",
            (now, now, org_id, org_id),
        )
        payments = cur.fetchall()
        cancelled = []
        for p in payments:
            if p["purpose"] == "purchase" and p["subscription_id"]:
                cur.execute(
                    "UPDATE subscriptions SET status='cancelled', updated_at=%s "
                    "WHERE id=%s AND status='pending_payment' RETURNING id",
                    (now, p["subscription_id"]),
                )
                row = cur.fetchone()
                if row:
                    _insert_sub_event(cur, row["id"], "pending_payment", "cancelled", "payment_expired", None, now)
                    cancelled.append(str(row["id"]))
        return {"expired_payments": [str(p["id"]) for p in payments], "cancelled_subscriptions": cancelled}

    return db.run_tx(op)


# ---------------------------------------------------------------------------
# Org payment history, invoices, refunds, revenue, reconciliation
# ---------------------------------------------------------------------------

def _require_finance(actor: dict) -> None:
    if not (actor["role"] in FINANCE_ROLES or is_org_admin(actor)):
        raise AccessDeniedError("organization owner/admin/finance role required", code="finance_role_required")


def list_payments(actor_id: str) -> list[dict]:
    def op(cur):
        actor = get_actor(cur, actor_id)
        _require_finance(actor)
        cur.execute(
            "SELECT id, org_id, subscription_id, purpose, plan_code, billing_periods, amount_minor, currency, "
            "description, status, provider, provider_order_ref, offer_code, expires_at, confirmed_at, created_at "
            "FROM payments WHERE org_id=%s ORDER BY created_at DESC, id DESC",
            (actor["org_id"],),
        )
        return [to_dict(r) for r in cur.fetchall()]
    return db.run_tx(op)


def get_payment(actor_id: str, payment_id: str) -> dict:
    pid = as_uuid(payment_id, "payment_id")

    def op(cur):
        actor = get_actor(cur, actor_id)
        _require_finance(actor)
        cur.execute(
            "SELECT id, org_id, subscription_id, purpose, plan_code, billing_periods, amount_minor, currency, "
            "description, status, provider, provider_order_ref, offer_code, expires_at, confirmed_at, created_at "
            "FROM payments WHERE id=%s AND org_id=%s",
            (pid, actor["org_id"]),
        )
        row = cur.fetchone()
        if row is None:
            raise NotFoundError("payment not found", code="payment_not_found")
        view = to_dict(row)
        cur.execute("SELECT * FROM refunds WHERE payment_id=%s ORDER BY created_at", (pid,))
        view["refunds"] = [to_dict(r) for r in cur.fetchall()]
        cur.execute("SELECT * FROM invoices WHERE payment_id=%s", (pid,))
        view["invoice"] = to_dict(cur.fetchone())
        return view
    return db.run_tx(op)


def issue_invoice(actor_id: str, payment_id: str, now: datetime | None = None) -> dict:
    now = resolve_now(now)
    pid = as_uuid(payment_id, "payment_id")

    def op(cur):
        actor = get_actor(cur, actor_id)
        _require_finance(actor)
        cur.execute("SELECT * FROM payments WHERE id=%s AND org_id=%s FOR UPDATE", (pid, actor["org_id"]))
        payment = cur.fetchone()
        if payment is None:
            raise NotFoundError("payment not found", code="payment_not_found")
        if payment["status"] not in ("confirmed", "partially_refunded", "refunded"):
            raise InvalidStateError("invoice requires a confirmed payment", code="payment_not_confirmed")
        cur.execute("SELECT * FROM invoices WHERE payment_id=%s", (pid,))
        existing = cur.fetchone()
        if existing is not None:
            view = to_dict(existing)
            view["replayed"] = True
            return view
        number = f"INV-{payment['confirmed_at'].strftime('%Y%m%d')}-{str(pid).split('-')[0].upper()}"
        cur.execute(
            "INSERT INTO invoices (invoice_number, payment_id, org_id, amount_minor, currency, issued_to, issued_at) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *",
            (number, pid, payment["org_id"], payment["amount_minor"], payment["currency"], payment["org_id"], now),
        )
        invoice = to_dict(cur.fetchone())
        invoice["replayed"] = False
        audit(cur, actor["org_id"], actor_id, "invoice_issued", "invoice", invoice["id"], {"payment_id": str(pid)})
        return invoice

    try:
        return db.run_tx(op)
    except psycopg2.errors.UniqueViolation:
        def replay(cur):
            cur.execute("SELECT * FROM invoices WHERE payment_id=%s", (pid,))
            view = to_dict(cur.fetchone())
            view["replayed"] = True
            return view
        return db.run_tx(replay)


def request_refund(
    actor_id: str,
    payment_id: str,
    reason: str,
    *,
    amount_minor: int | None = None,
    provider_refund_ref: str | None = None,
    now: datetime | None = None,
    _fault: Callable[[str], None] | None = None,
) -> dict:
    """Record a refund on a confirmed payment (local mock executes immediately).

    Policy: refunds adjust revenue only; they do not automatically cancel or
    shorten the subscription (documented limitation).
    """
    now = resolve_now(now)
    _fault = _fault or noop_fault
    pid = as_uuid(payment_id, "payment_id")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 500:
        raise ValidationError("refund reason is required (1..500 chars)", code="reason_required")
    if amount_minor is not None and (isinstance(amount_minor, bool) or not isinstance(amount_minor, int) or amount_minor <= 0):
        raise ValidationError("amount_minor must be a positive integer", code="invalid_amount")

    def op(cur):
        actor = get_actor(cur, actor_id)
        _require_finance(actor)
        cur.execute("SELECT * FROM payments WHERE id=%s AND org_id=%s FOR UPDATE", (pid, actor["org_id"]))
        payment = cur.fetchone()
        if payment is None:
            raise NotFoundError("payment not found", code="payment_not_found")
        if payment["provider"] != MOCK_PROVIDER:
            raise InvalidStateError("sandbox refund must be reconciled with the provider",code="sandbox_refund_requires_reconciliation")
        if payment["status"] not in ("confirmed", "partially_refunded"):
            raise InvalidStateError(
                f"cannot refund a payment in status {payment['status']}", code="invalid_payment_state"
            )
        cur.execute("SELECT * FROM payment_confirmations WHERE payment_id=%s", (pid,))
        conf = cur.fetchone()
        cur.execute(
            "SELECT COALESCE(SUM(amount_minor),0) AS refunded FROM refunds "
            "WHERE payment_id=%s AND status IN ('requested','refunded')",
            (pid,),
        )
        already = int(cur.fetchone()["refunded"])
        remaining = int(conf["confirmed_amount_minor"]) - already
        amount = remaining if amount_minor is None else amount_minor
        if amount > remaining:
            raise ValidationError(
                f"refund exceeds refundable remaining amount ({remaining})", code="refund_exceeds_payment"
            )
        ref = provider_refund_ref or f"MOCK-RFND-{uuid.uuid4().hex[:20].upper()}"
        cur.execute(
            "INSERT INTO refunds (payment_id, org_id, amount_minor, reason, status, provider_refund_ref, requested_by, created_at) "
            "VALUES (%s,%s,%s,%s,'refunded',%s,%s,%s) RETURNING *",
            (pid, payment["org_id"], amount, reason.strip(), ref, actor_id, now),
        )
        refund = dict(cur.fetchone())
        _fault("after_refund_insert")
        cur.execute(
            "INSERT INTO revenue_entries (org_id, payment_id, refund_id, kind, amount_minor, currency, occurred_at) "
            "VALUES (%s,%s,%s,'refund',%s,%s,%s)",
            (payment["org_id"], pid, refund["id"], -amount, conf["currency"], now),
        )
        new_status = "refunded" if already + amount >= int(conf["confirmed_amount_minor"]) else "partially_refunded"
        cur.execute("UPDATE payments SET status=%s, updated_at=%s WHERE id=%s", (new_status, now, pid))
        _fault("after_refund_applied")
        audit(cur, payment["org_id"], actor_id, "refund_recorded", "refund", refund["id"], {
            "payment_id": str(pid), "amount_minor": amount, "mock_only": True,
        })
        view = to_dict(refund)
        view["payment_status"] = new_status
        view["mock_only"] = True
        return view

    return db.run_tx(op)


def sandbox_browser_stage(fields: dict[str, str]) -> str:
    references = [
        (provider, fields[key])
        for provider, key in (("vnpay", "vnp_TxnRef"), ("momo", "orderId"), ("zalopay", "apptransid"))
        if key in fields
    ]
    if len(references) != 1 or not ORDER_REF_RE.fullmatch(references[0][1]):
        return "pending"
    provider_name, reference = references[0]

    def load(cur):
        cur.execute(
            "SELECT id, provider, provider_order_ref, provider_merchant, status, amount_minor, currency, created_at "
            "FROM payments WHERE provider=%s AND provider_order_ref=%s",
            (provider_name, reference),
        )
        return cur.fetchone()

    order = db.run_tx(load)
    if not order:
        return "pending"
    if order["status"] in {"confirmed", "partially_refunded", "refunded"}:
        return "success"
    if order["status"] in {"failed", "expired"}:
        return "failure"

    try:
        provider = get_provider(provider_name)
        if provider.merchant != order["provider_merchant"]:
            return "pending"
        amount, _ = provider.browser_return(fields)
        if amount != order["amount_minor"]:
            return "pending"
    except (C03Error, KeyError, ValueError, OverflowError, OSError):
        return "pending"

    try:
        result = provider.query_transaction(order)
    except (C03Error, KeyError, ValueError, OverflowError, OSError):
        result = None
    if result and result["order_ref"] == reference and result["currency"] == order["currency"]:
        if (result["status"] == "succeeded" and result["txn_ref"] not in {"0", "None", ""}
                and result["amount_minor"] == order["amount_minor"]):
            return "success"
        if result["status"] in {"failed", "cancelled", "expired", "attempt_failed"}:
            return "failure"
    return "pending"


def reconcile_sandbox(actor_id, payment_id):
    pid=as_uuid(payment_id,"payment_id")

    def load(cur):
        actor=get_actor(cur,actor_id)
        _require_finance(actor)
        cur.execute("SELECT * FROM payments WHERE id=%s AND org_id=%s",(pid,actor["org_id"]))
        row=cur.fetchone()
        if row is None:
            raise NotFoundError("payment not found",code="payment_not_found")
        return dict(row)
    order=db.run_tx(load)
    if order["provider"] == MOCK_PROVIDER:
        raise ValidationError("reconcile mock through its ledger",code="mock_only")
    provider=get_provider(order["provider"])
    if order["provider_merchant"] != provider.merchant:
        raise InvalidStateError("merchant configuration changed",code="merchant_mismatch")
    result=provider.query_transaction(order)
    if result["order_ref"] != order["provider_order_ref"]:
        raise CallbackRejected("order_mismatch")
    if result["status"]=="succeeded" and result["txn_ref"] in ("0","None",""):
        raise CallbackRejected("missing_transaction_id")
    if result["status"] in ("succeeded","failed","expired","cancelled"):
        identity=hashlib.sha256(str(pid).encode()+b":query").hexdigest()
        applied=apply_sandbox_event(provider.name,result,identity)
    else:
        applied={"outcome":"no_change"}
    return {"payment_id":str(pid),"provider":provider.name,"provider_status":result["status"],
            **{k: result[k] for k in ("result_code", "sub_result_code", "payment_method") if k in result},
            **applied}


def revenue_report(actor_id: str) -> dict:
    def op(cur):
        actor = get_actor(cur, actor_id)
        _require_finance(actor)
        cur.execute(
            "SELECT COALESCE(SUM(amount_minor) FILTER (WHERE kind='confirmed'),0) AS confirmed_minor, "
            "COALESCE(-SUM(amount_minor) FILTER (WHERE kind='refund'),0) AS refunded_minor, "
            "COALESCE(SUM(amount_minor),0) AS net_minor, "
            "COUNT(*) FILTER (WHERE kind='confirmed') AS confirmed_count, "
            "COUNT(*) FILTER (WHERE kind='refund') AS refund_count "
            "FROM revenue_entries WHERE org_id=%s",
            (actor["org_id"],),
        )
        row = dict(cur.fetchone())
        row["org_id"] = actor["org_id"]
        row["confirmed_minor"] = int(row["confirmed_minor"])
        row["refunded_minor"] = int(row["refunded_minor"])
        row["net_minor"] = int(row["net_minor"])
        row["confirmed_count"] = int(row["confirmed_count"])
        row["refund_count"] = int(row["refund_count"])
        return row
    return db.run_tx(op)


def record_mock_provider_txn(payload: dict) -> dict:
    """LOCAL MOCK ONLY: record what the mock provider 'reports' as paid.

    Used by reconciliation demos. Verifies the mock signature first so a
    tampered payload is never added to the simulated provider ledger.
    """
    from .providers import verify_mock_signature

    if not isinstance(payload, dict) or not verify_mock_signature(payload):
        raise SignatureError("mock signature invalid; ledger not written")
    validate_callback_shape(payload)
    norm = {
        "order_ref": payload["order_ref"],
        "txn_ref": payload["txn_ref"],
        "amount_minor": payload["amount_minor"],
        "currency": payload["currency"],
        "status": payload["status"],
    }

    def op(cur):
        cur.execute(
            "INSERT INTO mock_provider_transactions (provider_txn_ref, order_ref, amount_minor, currency, status, "
            "signed_payload, signature) VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s) "
            "ON CONFLICT (provider_txn_ref) DO NOTHING RETURNING provider_txn_ref",
            (norm["txn_ref"], norm["order_ref"], norm["amount_minor"], norm["currency"], norm["status"],
             db.psycopg2.extras.Json(payload), payload["signature"]),
        )
        row = cur.fetchone()
        return {"recorded": row is not None, "provider_txn_ref": norm["txn_ref"]}
    return db.run_tx(op)


def reconcile_mock(now: datetime | None = None, *, org_id: str | None = None) -> dict:
    """Reconciliation demo against the LOCAL MOCK ledger + internal invariants."""
    now = resolve_now(now)

    def op(cur):
        cur.execute(
            "SELECT m.* FROM mock_provider_transactions m WHERE m.status='succeeded' "
            "AND (%s IS NULL OR EXISTS (SELECT 1 FROM payments p WHERE p.provider='mock' "
            "AND p.provider_order_ref=m.order_ref AND p.org_id=%s)) ORDER BY m.created_at",
            (org_id, org_id),
        )
        ledger = cur.fetchall()
        cur.execute(
            "SELECT p.id, p.provider_order_ref, p.amount_minor, p.currency, c.provider_txn_ref, c.confirmed_amount_minor "
            "FROM payments p JOIN payment_confirmations c ON c.payment_id=p.id WHERE p.status IN ('confirmed','partially_refunded','refunded') "
            "AND (%s IS NULL OR p.org_id=%s) ORDER BY p.created_at",
            (org_id, org_id),
        )
        confirmed = cur.fetchall()
        ledger_by_txn = {r["provider_txn_ref"]: r for r in ledger}
        confirmed_by_txn = {r["provider_txn_ref"]: r for r in confirmed}

        missing_local = []
        for r in ledger:
            local = confirmed_by_txn.get(r["provider_txn_ref"])
            if local is None:
                missing_local.append({"provider_txn_ref": r["provider_txn_ref"], "order_ref": r["order_ref"],
                                      "amount_minor": int(r["amount_minor"])})
            elif (
                int(local["confirmed_amount_minor"]) != int(r["amount_minor"])
                or local["currency"] != r["currency"]
                or local["provider_order_ref"] != r["order_ref"]
            ):
                missing_local.append({"provider_txn_ref": r["provider_txn_ref"], "order_ref": r["order_ref"],
                                      "amount_minor": int(r["amount_minor"]), "reason": "mismatch_with_local_confirmation"})
        missing_provider = [
            {"provider_txn_ref": c["provider_txn_ref"], "order_ref": c["provider_order_ref"],
             "amount_minor": int(c["confirmed_amount_minor"])}
            for c in confirmed if c["provider_txn_ref"] not in ledger_by_txn
        ]
        cur.execute(
            "SELECT p.id FROM payments p LEFT JOIN revenue_entries r ON r.payment_id=p.id AND r.kind='confirmed' "
            "WHERE p.status IN ('confirmed','partially_refunded','refunded') AND r.id IS NULL "
            "AND (%s IS NULL OR p.org_id=%s)",
            (org_id, org_id),
        )
        confirmed_without_revenue = [str(r["id"]) for r in cur.fetchall()]
        cur.execute(
            "SELECT r.id FROM revenue_entries r LEFT JOIN payments p ON p.id=r.payment_id AND "
            "p.status IN ('confirmed','partially_refunded','refunded') WHERE r.kind='confirmed' AND p.id IS NULL "
            "AND (%s IS NULL OR r.org_id=%s)",
            (org_id, org_id),
        )
        revenue_without_confirmed_payment = [str(r["id"]) for r in cur.fetchall()]
        # Renewals extend an existing subscription and do not set activated_by_payment_id,
        # so the activation check applies to purchase/upgrade payments only.
        cur.execute(
            "SELECT p.id FROM payments p LEFT JOIN subscriptions s ON s.activated_by_payment_id=p.id "
            "WHERE p.status IN ('confirmed','partially_refunded','refunded') "
            "AND p.purpose IN ('purchase','upgrade') AND s.id IS NULL AND (%s IS NULL OR p.org_id=%s)",
            (org_id, org_id),
        )
        confirmed_without_effect = [str(r["id"]) for r in cur.fetchall()]
        internal_clean = not (confirmed_without_revenue or revenue_without_confirmed_payment or confirmed_without_effect)
        clean = internal_clean and not missing_local and not missing_provider
        return {
            "checked_at": now.isoformat(),
            "mock_ledger_entries": len(ledger),
            "local_confirmed_payments": len(confirmed),
            "missing_local": missing_local,
            "missing_provider": missing_provider,
            "confirmed_without_revenue": confirmed_without_revenue,
            "revenue_without_confirmed_payment": revenue_without_confirmed_payment,
            "confirmed_without_effect": confirmed_without_effect,
            "internal_clean": internal_clean,
            "clean": clean,
        }
    return db.run_tx(op)


__all__ = [
    "create_checkout", "handle_provider_callback", "expire_stale_payments", "list_payments",
    "get_payment", "issue_invoice", "request_refund", "revenue_report", "record_mock_provider_txn",
    "reconcile_mock", "build_mock_callback", "parse_iso", "payment_ttl_minutes", "replay_window_seconds",
]
