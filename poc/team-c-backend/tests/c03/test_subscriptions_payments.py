"""Subscription lifecycle, payment confirmation, renewal, upgrade, refunds, offers."""

from datetime import datetime, timedelta, timezone

import pytest

from c03 import db, entitlements, payments
from c03.errors import (
    AccessDeniedError,
    DuplicateError,
    InjectedFault,
    InvalidStateError,
    NotFoundError,
    ProviderNotConfiguredError,
    ValidationError,
)
from c03.providers import get_provider
from helpers import NOW, active_org, callback_for, count, deliver, ent_row, new_org, plan, rows, scalar

DAY = timedelta(days=1)


def test_plans_seeded_with_multiple_tiers_and_limits():
    plans = {p["code"]: p for p in rows("SELECT * FROM plans")}
    assert {"base_standard", "base_plus", "extended_pro", "extended_business"} <= set(plans)
    assert plans["base_standard"]["tier"] == "base"
    assert plans["extended_pro"]["tier"] == "extended"
    assert plans["base_standard"]["seat_limit"] < plans["extended_pro"]["seat_limit"]
    assert plans["base_standard"]["storage_limit_bytes"] < plans["extended_pro"]["storage_limit_bytes"]
    assert plans["extended_pro"]["restricted_features"]["audit_export"] is True
    assert "audit_export" not in plans["base_standard"]["restricted_features"]


def test_purchase_checkout_requires_org_finance_or_admin_role():
    ctx = new_org("org_a")
    with pytest.raises(AccessDeniedError) as exc:
        payments.create_checkout(ctx["member"], "base_standard", "purchase", idempotency_key="k1", now=NOW)
    assert exc.value.code == "finance_role_required"
    with pytest.raises(AccessDeniedError) as exc:
        payments.create_checkout("nobody", "base_standard", "purchase", idempotency_key="k1", now=NOW)
    assert exc.value.code == "actor_not_found"
    assert count("payments") == 0
    # finance role (not org admin) may purchase
    out = payments.create_checkout(ctx["finance"], "base_standard", "purchase", idempotency_key="k2", now=NOW)
    assert out["status"] == "pending"


def test_purchase_creates_pending_only_no_entitlement_before_confirmation():
    ctx = new_org("org_a")
    out = payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="k1", now=NOW)
    assert out["status"] == "pending"
    assert out["amount_minor"] == 199000
    assert out["provider"] == "mock" and out["mock_only"] is True
    assert out["checkout_url"].startswith("mock://checkout/MOCK-ORD-")
    assert out["expires_at"] == NOW + timedelta(minutes=15)
    subs = rows("SELECT * FROM subscriptions WHERE org_id='org_a'")
    assert len(subs) == 1 and subs[0]["status"] == "pending_payment" and subs[0]["term_start"] is None
    assert entitlements.get_entitlements(ctx["owner"], now=NOW)["active"] is False
    assert count("org_entitlements") == 0
    assert count("revenue_entries") == 0
    assert count("payment_confirmations") == 0


def test_activation_occurs_only_after_confirmed_payment():
    ctx = new_org("org_a")
    out = payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="k1", now=NOW)
    result = deliver(out["id"], event_id="evt-1", txn_ref="TXN-1", now=NOW)
    assert result["outcome"] == "applied" and result["payment_status"] == "confirmed"
    sub = rows("SELECT * FROM subscriptions WHERE id=%s", (result["subscription_id"],))[0]
    assert sub["status"] == "active"
    assert sub["term_start"] == NOW
    assert sub["term_end"] == NOW + 30 * DAY
    assert str(sub["activated_by_payment_id"]) == out["id"]
    pay = rows("SELECT * FROM payments WHERE id=%s", (out["id"],))[0]
    assert pay["status"] == "confirmed" and pay["confirmed_at"] == NOW
    conf = rows("SELECT * FROM payment_confirmations WHERE payment_id=%s", (out["id"],))[0]
    assert conf["provider_txn_ref"] == "TXN-1" and conf["confirmed_amount_minor"] == 199000
    assert conf["signature_verified"] is True
    ent = ent_row("org_a")
    p = plan("base_standard")
    assert ent["plan_code"] == "base_standard"
    assert ent["seat_limit"] == p["seat_limit"]
    assert ent["storage_limit_bytes"] == p["storage_limit_bytes"]
    assert ent["ai_limits"] == p["ai_limits"]
    assert ent["seats_used"] == 0 and ent["storage_used_bytes"] == 0
    assert count("revenue_entries", "org_id='org_a' AND kind='confirmed'") == 1
    view = entitlements.get_entitlements(ctx["owner"], now=NOW)
    assert view["active"] is True and view["plan_code"] == "base_standard"
    assert view["seats"] == {"used": 0, "limit": p["seat_limit"], "remaining": p["seat_limit"]}


def test_checkout_idempotency_replay_returns_same_payment():
    ctx = new_org("org_a")
    first = payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="same-key", now=NOW)
    second = payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="same-key", now=NOW)
    assert second["id"] == first["id"] and second["replayed"] is True and first["replayed"] is False
    assert count("payments") == 1
    assert count("subscriptions") == 1


def test_second_checkout_while_pending_is_rejected():
    ctx = new_org("org_a")
    payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="k1", now=NOW)
    with pytest.raises(InvalidStateError) as exc:
        payments.create_checkout(ctx["owner"], "base_plus", "purchase", idempotency_key="k2", now=NOW)
    assert exc.value.code == "checkout_in_progress"
    assert count("payments") == 1


def test_purchase_blocked_when_subscription_already_active():
    ctx = active_org("org_a")
    with pytest.raises(InvalidStateError) as exc:
        payments.create_checkout(ctx["owner"], "base_plus", "purchase", idempotency_key="k2", now=NOW)
    assert exc.value.code == "already_subscribed"
    assert count("subscriptions", "org_id='org_a'") == 1


def test_renewal_adds_time_once_and_records_payment():
    ctx = active_org("org_a")  # term_end = NOW + 30d
    out = payments.create_checkout(
        ctx["owner"], "base_standard", "renewal", subscription_id=ctx["subscription_id"],
        billing_periods=2, idempotency_key="renew-1", now=NOW,
    )
    assert out["amount_minor"] == 2 * 199000
    assert out["purpose"] == "renewal"
    result = deliver(out["id"], event_id="evt-renew", txn_ref="TXN-RENEW", now=NOW)
    assert result["outcome"] == "applied" and result["subscription_id"] == ctx["subscription_id"]
    sub = rows("SELECT * FROM subscriptions WHERE id=%s", (ctx["subscription_id"],))[0]
    assert sub["status"] == "active"
    assert sub["term_end"] == NOW + 90 * DAY  # 30 + 2*30, added once
    assert sub["activated_by_payment_id"] is not None
    assert count("payments", "org_id='org_a' AND purpose='renewal' AND status='confirmed'") == 1
    assert count("revenue_entries", "org_id='org_a' AND kind='confirmed'") == 2
    rev = payments.revenue_report(ctx["owner"])
    assert rev["confirmed_minor"] == 199000 + 398000
    assert count("subscriptions", "org_id='org_a'") == 1


def test_renewal_of_expired_subscription_reactivates_at_confirmation_time():
    ctx = active_org("org_a")
    after_expiry = NOW + 31 * DAY
    view = entitlements.get_entitlements(ctx["owner"], now=after_expiry)
    assert view["active"] is False
    sub = rows("SELECT * FROM subscriptions WHERE id=%s", (ctx["subscription_id"],))[0]
    assert sub["status"] == "expired"
    events = rows("SELECT * FROM subscription_events WHERE subscription_id=%s ORDER BY id", (ctx["subscription_id"],))
    assert (events[-1]["from_status"], events[-1]["to_status"], events[-1]["reason"]) == ("active", "expired", "term_ended")

    out = payments.create_checkout(
        ctx["owner"], "base_standard", "renewal", subscription_id=ctx["subscription_id"],
        idempotency_key="renew-expired", now=after_expiry,
    )
    with pytest.raises(InvalidStateError) as exc:
        entitlements.add_member(ctx["owner"], "m-while-expired", now=after_expiry)
    assert exc.value.code == "subscription_expired" or exc.value.code == "subscription_required"
    res = deliver(out["id"], event_id="evt-renew-expired", now=after_expiry)
    assert res["outcome"] == "applied"
    sub = rows("SELECT * FROM subscriptions WHERE id=%s", (ctx["subscription_id"],))[0]
    assert sub["status"] == "active"
    assert sub["term_start"] == after_expiry
    assert sub["term_end"] == after_expiry + 30 * DAY
    assert entitlements.get_entitlements(ctx["owner"], now=after_expiry)["active"] is True


def test_renewal_validation_states_and_cross_tenant():
    ctx = active_org("org_a")
    other = new_org("org_b")
    with pytest.raises(NotFoundError) as exc:
        payments.create_checkout(
            other["owner"], "base_standard", "renewal", subscription_id=ctx["subscription_id"],
            idempotency_key="k", now=NOW,
        )
    assert exc.value.code == "subscription_not_found"
    with pytest.raises(ValidationError) as exc:
        payments.create_checkout(
            ctx["owner"], "base_plus", "renewal", subscription_id=ctx["subscription_id"],
            idempotency_key="k2", now=NOW,
        )
    assert exc.value.code == "plan_mismatch"
    with pytest.raises(ValidationError) as exc:
        payments.create_checkout(ctx["owner"], "base_standard", "renewal", idempotency_key="k3", now=NOW)
    assert exc.value.code == "invalid_subscription"
    with pytest.raises(ValidationError) as exc:
        payments.create_checkout(
            ctx["owner"], "base_standard", "renewal", subscription_id=ctx["subscription_id"],
            billing_periods=13, idempotency_key="k4", now=NOW,
        )
    assert exc.value.code == "invalid_billing_periods"


def test_upgrade_policy_immediate_new_term_no_proration_and_usage_carried():
    ctx = active_org("org_a")  # base_standard: seats 3, summarize 20, extract 5
    entitlements.add_member(ctx["owner"], "emp-1", now=NOW)
    entitlements.add_member(ctx["owner"], "emp-2", now=NOW)
    entitlements.consume_ai(ctx["owner"], "summarize", units=5, idempotency_key="ai-1", now=NOW)
    upgrade_at = NOW + 10 * DAY

    # lower/equal plan is not an upgrade
    with pytest.raises(ValidationError) as exc:
        payments.create_checkout(
            ctx["owner"], "base_standard", "upgrade", subscription_id=ctx["subscription_id"],
            idempotency_key="up-0", now=upgrade_at,
        )
    assert exc.value.code == "not_an_upgrade"
    # renewal with a different plan is rejected (use upgrade)
    with pytest.raises(ValidationError) as exc:
        payments.create_checkout(
            ctx["owner"], "extended_pro", "renewal", subscription_id=ctx["subscription_id"],
            idempotency_key="up-r", now=upgrade_at,
        )
    assert exc.value.code == "plan_mismatch"

    out = payments.create_checkout(
        ctx["owner"], "extended_pro", "upgrade", subscription_id=ctx["subscription_id"],
        idempotency_key="up-1", now=upgrade_at,
    )
    assert out["amount_minor"] == 899000  # full new-plan price, no proration
    assert "no proration" in out["description"]
    # old subscription keeps running until the payment is confirmed
    old = rows("SELECT * FROM subscriptions WHERE id=%s", (ctx["subscription_id"],))[0]
    assert old["status"] == "active" and old["plan_code"] == "base_standard"

    res = deliver(out["id"], event_id="evt-upgrade", txn_ref="TXN-UP", now=upgrade_at)
    assert res["outcome"] == "applied"
    new_id = res["subscription_id"]
    assert new_id != ctx["subscription_id"]
    old = rows("SELECT * FROM subscriptions WHERE id=%s", (ctx["subscription_id"],))[0]
    new = rows("SELECT * FROM subscriptions WHERE id=%s", (new_id,))[0]
    assert old["status"] == "superseded" and str(old["superseded_by"]) == new_id
    assert new["status"] == "active" and new["plan_code"] == "extended_pro"
    assert new["term_start"] == upgrade_at
    assert new["term_end"] == upgrade_at + 30 * DAY  # new full term, unused base time not credited
    assert str(new["activated_by_payment_id"]) == out["id"]

    ent = ent_row("org_a")
    p = plan("extended_pro")
    assert ent["subscription_id"] == __import__("uuid").UUID(new_id)
    assert ent["plan_code"] == "extended_pro"
    assert ent["seat_limit"] == p["seat_limit"] == 20
    assert ent["storage_limit_bytes"] == p["storage_limit_bytes"]
    assert ent["seats_used"] == 2  # usage carried over
    assert ent["restricted_features"]["audit_export"] is True
    win = rows("SELECT * FROM ai_usage_windows WHERE org_id='org_a' AND feature='summarize'")[0]
    assert win["used_units"] == 5 and win["limit_units"] == p["ai_limits"]["summarize"] == 200
    assert count("subscriptions", "org_id='org_a' AND status='active'") == 1
    assert entitlements.check_feature(ctx["owner"], "audit_export", now=upgrade_at)["allowed"] is True

    # pending or expired subscriptions cannot be upgraded
    with pytest.raises(InvalidStateError) as exc:
        payments.create_checkout(
            ctx["owner"], "extended_business", "upgrade", subscription_id=ctx["subscription_id"],
            idempotency_key="up-old", now=upgrade_at,
        )
    assert exc.value.code == "invalid_subscription_state"


def test_upgrade_to_base_plus_is_allowed_higher_price():
    ctx = active_org("org_a")
    out = payments.create_checkout(
        ctx["owner"], "base_plus", "upgrade", subscription_id=ctx["subscription_id"],
        idempotency_key="up-plus", now=NOW,
    )
    assert out["amount_minor"] == 399000
    res = deliver(out["id"], event_id="evt-up-plus", now=NOW)
    ent = ent_row("org_a")
    assert ent["plan_code"] == "base_plus" and ent["seat_limit"] == plan("base_plus")["seat_limit"]
    assert res["subscription_id"] != ctx["subscription_id"]


def test_expiry_is_persisted_with_event_and_blocks_operations():
    from c03.common import expire_due_subscriptions

    ctx = active_org("org_a")
    late = NOW + 30 * DAY  # term_end is exactly NOW+30d -> term_end <= now expires
    expired = [e["id"] for e in expire_due_subscriptions(late)]
    assert ctx["subscription_id"] in expired
    sub = rows("SELECT * FROM subscriptions WHERE id=%s", (ctx["subscription_id"],))[0]
    assert sub["status"] == "expired"
    ev = rows("SELECT * FROM subscription_events WHERE subscription_id=%s ORDER BY id", (ctx["subscription_id"],))
    assert (ev[-1]["from_status"], ev[-1]["to_status"], ev[-1]["reason"]) == ("active", "expired", "term_ended")
    assert entitlements.get_entitlements(ctx["owner"], now=late)["active"] is False
    with pytest.raises(InvalidStateError) as exc:
        entitlements.add_member(ctx["owner"], "late-member", now=late)
    assert exc.value.code == "subscription_required"
    with pytest.raises(InvalidStateError):
        entitlements.upload_object(ctx["owner"], "late.pdf", 10, now=late)
    with pytest.raises(InvalidStateError):
        entitlements.consume_ai(ctx["owner"], "summarize", idempotency_key="late-ai", now=late)
    with pytest.raises(InvalidStateError):
        entitlements.check_feature(ctx["owner"], "audit_export", now=late)
    # second expiry run is a no-op (idempotent)
    assert expire_due_subscriptions(late) == []


def test_org_payment_history_is_org_scoped_and_role_limited():
    a = active_org("org_a")
    b = active_org("org_b", "base_plus")
    payments.create_checkout(a["owner"], "base_standard", "renewal", subscription_id=a["subscription_id"],
                             idempotency_key="hist-1", now=NOW)
    hist_a = payments.list_payments(a["owner"])
    hist_b = payments.list_payments(b["owner"])
    assert len(hist_a) == 2 and all(p["org_id"] == "org_a" for p in hist_a)
    assert len(hist_b) == 1 and hist_b[0]["org_id"] == "org_b"
    assert hist_b[0]["amount_minor"] == 399000
    with pytest.raises(AccessDeniedError) as exc:
        payments.list_payments(a["member"])
    assert exc.value.code == "finance_role_required"
    # fetching another org's payment by id is not found
    with pytest.raises(NotFoundError):
        payments.get_payment(b["owner"], a["payment_id"])
    detail = payments.get_payment(a["owner"], a["payment_id"])
    assert detail["status"] == "confirmed" and detail["invoice"] is None


def test_invoice_requires_confirmed_payment_and_is_idempotent():
    ctx = new_org("org_a")
    out = payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="inv-1", now=NOW)
    with pytest.raises(InvalidStateError) as exc:
        payments.issue_invoice(ctx["owner"], out["id"], now=NOW)
    assert exc.value.code == "payment_not_confirmed"
    deliver(out["id"], event_id="evt-inv", now=NOW)
    inv = payments.issue_invoice(ctx["owner"], out["id"], now=NOW)
    assert inv["invoice_number"].startswith("INV-20261222-")
    assert inv["amount_minor"] == 199000 and inv["replayed"] is False
    again = payments.issue_invoice(ctx["owner"], out["id"], now=NOW)
    assert again["id"] == inv["id"] and again["replayed"] is True
    assert again["invoice_number"] == inv["invoice_number"]
    assert count("invoices") == 1
    with pytest.raises(AccessDeniedError):
        payments.issue_invoice(ctx["member"], out["id"], now=NOW)


def test_refund_partial_full_and_revenue_no_duplicate_counting():
    ctx = active_org("org_a")
    pid = ctx["payment_id"]
    r1 = payments.request_refund(ctx["owner"], pid, "partial synthetic refund", amount_minor=50000, now=NOW)
    assert r1["status"] == "refunded" and r1["amount_minor"] == 50000 and r1["payment_status"] == "partially_refunded"
    rev = payments.revenue_report(ctx["owner"])
    assert (rev["confirmed_minor"], rev["refunded_minor"], rev["net_minor"]) == (199000, 50000, 149000)
    assert (rev["confirmed_count"], rev["refund_count"]) == (1, 1)

    with pytest.raises(ValidationError) as exc:
        payments.request_refund(ctx["owner"], pid, "too much", amount_minor=149001, now=NOW)
    assert exc.value.code == "refund_exceeds_payment"
    r2 = payments.request_refund(ctx["owner"], pid, "refund remainder", now=NOW)
    assert r2["amount_minor"] == 149000 and r2["payment_status"] == "refunded"
    rev = payments.revenue_report(ctx["owner"])
    assert (rev["confirmed_minor"], rev["refunded_minor"], rev["net_minor"]) == (199000, 199000, 0)
    assert count("revenue_entries", "kind='confirmed'") == 1
    with pytest.raises(InvalidStateError):
        payments.request_refund(ctx["owner"], pid, "again", now=NOW)
    with pytest.raises(ValidationError) as exc:
        payments.request_refund(ctx["owner"], pid, "", now=NOW)
    assert exc.value.code == "reason_required"
    with pytest.raises(AccessDeniedError):
        payments.request_refund(ctx["member"], pid, "not finance", now=NOW)
    # A late different callback for the refunded payment is rejected, no extra revenue.
    payload = callback_for(pid, event_id="evt-after-refund", txn_ref="TXN-LATE", now=NOW)
    with pytest.raises(payments.CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.reason == "invalid_payment_state"
    assert count("revenue_entries") == 3  # 1 confirmed + 2 refund rows
    # refund on a pending payment is invalid
    ctx2 = new_org("org_b")
    p2 = payments.create_checkout(ctx2["owner"], "base_standard", "purchase", idempotency_key="inv-p", now=NOW)
    with pytest.raises(InvalidStateError) as exc:
        payments.request_refund(ctx2["owner"], p2["id"], "pending", now=NOW)
    assert exc.value.code == "invalid_payment_state"


def test_time_bound_offer_honoured_only_inside_window():
    def add_offer(cur):
        cur.execute(
            "INSERT INTO offers (code, plan_code, discount_minor, valid_from, valid_until, description) "
            "VALUES ('dec_pro_100k', 'extended_pro', 100000, %s, %s, 'Synthetic December offer')",
            (NOW - DAY, NOW + DAY),
        )
    db.run_tx(add_offer)
    a, b, c, d = new_org("org_a"), new_org("org_b"), new_org("org_c"), new_org("org_d")
    out = payments.create_checkout(a["owner"], "extended_pro", "purchase", idempotency_key="off-1",
                                   offer_code="dec_pro_100k", now=NOW)
    assert out["amount_minor"] == 899000 - 100000 and out["offer_code"] == "dec_pro_100k"
    res = deliver(out["id"], event_id="evt-off-1", now=NOW)
    assert res["outcome"] == "applied"
    # after valid_until the same offer is refused
    with pytest.raises(ValidationError) as exc:
        payments.create_checkout(b["owner"], "extended_pro", "purchase", idempotency_key="off-2",
                                 offer_code="dec_pro_100k", now=NOW + 2 * DAY)
    assert exc.value.code == "offer_not_active"
    # before valid_from refused
    with pytest.raises(ValidationError) as exc:
        payments.create_checkout(c["owner"], "extended_pro", "purchase", idempotency_key="off-3",
                                 offer_code="dec_pro_100k", now=NOW - 2 * DAY)
    assert exc.value.code == "offer_not_active"
    # wrong plan
    with pytest.raises(ValidationError) as exc:
        payments.create_checkout(d["owner"], "base_standard", "purchase", idempotency_key="off-4",
                                 offer_code="dec_pro_100k", now=NOW)
    assert exc.value.code == "offer_not_applicable"
    # offers do not apply to renewals
    with pytest.raises(ValidationError) as exc:
        payments.create_checkout(a["owner"], "extended_pro", "renewal", subscription_id=res["subscription_id"],
                                 idempotency_key="off-5", offer_code="dec_pro_100k", now=NOW)
    assert exc.value.code == "offer_not_applicable"
    assert count("payments", "offer_code='dec_pro_100k'") == 1


@pytest.mark.parametrize(
    "fault_point",
    ["after_payment_insert", "after_payment_confirmed", "after_subscription_activated",
     "after_entitlement_created", "after_subscription_applied"],
)
def test_transactional_rollback_on_fault_leaves_no_partial_state(fault_point):
    ctx = new_org("org_a")

    def boom(point):
        if point == fault_point:
            raise InjectedFault(point)

    if fault_point == "after_payment_insert":
        with pytest.raises(InjectedFault):
            payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="f-1",
                                     now=NOW, _fault=boom)
        assert count("payments") == 0 and count("subscriptions") == 0 and count("audit_log") == 0
        return

    out = payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="f-1", now=NOW)
    payload = callback_for(out["id"], event_id="evt-fault", txn_ref="TXN-FAULT", now=NOW)
    with pytest.raises(InjectedFault):
        payments.handle_provider_callback("mock", payload, now=NOW, _fault=boom)
    # Nothing from the failed transaction survived: payment, subscription, revenue,
    # confirmation, entitlement, provider event, audit.
    assert rows("SELECT status FROM payments WHERE id=%s", (out["id"],))[0]["status"] == "pending"
    sub = rows("SELECT * FROM subscriptions WHERE org_id='org_a'")[0]
    assert sub["status"] == "pending_payment" and sub["term_start"] is None
    assert count("payment_confirmations") == 0
    assert count("revenue_entries") == 0
    assert count("org_entitlements") == 0
    assert count("provider_events") == 0
    # Retrying the same event id afterwards succeeds exactly once.
    res = payments.handle_provider_callback("mock", payload, now=NOW)
    assert res["outcome"] == "applied"
    assert count("revenue_entries") == 1 and count("org_entitlements") == 1


def test_renewal_and_upgrade_rollback_on_fault():
    ctx = active_org("org_a")
    renew = payments.create_checkout(ctx["owner"], "base_standard", "renewal",
                                     subscription_id=ctx["subscription_id"], idempotency_key="r-fault", now=NOW)
    payload = callback_for(renew["id"], event_id="evt-r-fault", now=NOW)

    def boom(point):
        if point == "after_renewal_applied":
            raise InjectedFault(point)

    with pytest.raises(InjectedFault):
        payments.handle_provider_callback("mock", payload, now=NOW, _fault=boom)
    sub = rows("SELECT * FROM subscriptions WHERE id=%s", (ctx["subscription_id"],))[0]
    assert sub["term_end"] == NOW + 30 * DAY  # term not extended
    assert rows("SELECT status FROM payments WHERE id=%s", (renew["id"],))[0]["status"] == "pending"
    assert count("revenue_entries") == 1  # only initial purchase
    assert payments.handle_provider_callback("mock", payload, now=NOW)["outcome"] == "applied"
    assert rows("SELECT term_end FROM subscriptions WHERE id=%s", (ctx["subscription_id"],))[0]["term_end"] == NOW + 60 * DAY

    up = payments.create_checkout(ctx["owner"], "extended_pro", "upgrade", subscription_id=ctx["subscription_id"],
                                  idempotency_key="u-fault", now=NOW)
    up_payload = callback_for(up["id"], event_id="evt-u-fault", now=NOW)

    def boom2(point):
        if point == "after_upgrade_applied":
            raise InjectedFault(point)

    with pytest.raises(InjectedFault):
        payments.handle_provider_callback("mock", up_payload, now=NOW, _fault=boom2)
    old = rows("SELECT * FROM subscriptions WHERE id=%s", (ctx["subscription_id"],))[0]
    assert old["status"] == "active" and old["superseded_by"] is None
    assert count("subscriptions", "org_id='org_a'") == 1
    assert ent_row("org_a")["plan_code"] == "base_standard"
    assert payments.handle_provider_callback("mock", up_payload, now=NOW)["outcome"] == "applied"
    assert count("subscriptions", "org_id='org_a' AND status='active'") == 1


def test_failed_payment_callback_does_not_activate_and_allows_new_checkout():
    ctx = new_org("org_a")
    out = payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="fail-1", now=NOW)
    res = deliver(out["id"], event_id="evt-fail", now=NOW, status="failed")
    assert res["outcome"] == "applied" and res["payment_status"] == "failed"
    assert rows("SELECT status FROM payments WHERE id=%s", (out["id"],))[0]["status"] == "failed"
    sub = rows("SELECT * FROM subscriptions WHERE org_id='org_a'")[0]
    assert sub["status"] == "cancelled"
    assert count("org_entitlements") == 0 and count("revenue_entries") == 0
    # new checkout allowed after failed attempt
    out2 = payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="fail-2", now=NOW)
    assert deliver(out2["id"], event_id="evt-ok", now=NOW)["outcome"] == "applied"
    assert count("subscriptions", "org_id='org_a' AND status='active'") == 1
    assert count("subscriptions", "org_id='org_a' AND status='cancelled'") == 1


def test_live_provider_adapters_are_blocked_and_report_missing_env(monkeypatch):
    for env_name in ("VNPAY_TMN_CODE", "VNPAY_HASH_SECRET", "VNPAY_SANDBOX_URL", "MOMO_PARTNER_CODE",
                     "MOMO_ACCESS_KEY", "MOMO_SECRET_KEY", "MOMO_SANDBOX_ENDPOINT", "ZALOPAY_APP_ID",
                     "ZALOPAY_KEY1", "ZALOPAY_KEY2", "ZALOPAY_SANDBOX_ENDPOINT"):
        monkeypatch.delenv(env_name, raising=False)
    for name, required in (
        ("vnpay", ["VNPAY_TMN_CODE", "VNPAY_HASH_SECRET", "VNPAY_SANDBOX_URL"]),
        ("momo", ["MOMO_PARTNER_CODE", "MOMO_ACCESS_KEY", "MOMO_SECRET_KEY", "MOMO_SANDBOX_ENDPOINT"]),
        ("zalopay", ["ZALOPAY_APP_ID", "ZALOPAY_KEY1", "ZALOPAY_KEY2", "ZALOPAY_SANDBOX_ENDPOINT"]),
    ):
        prov = get_provider(name)
        with pytest.raises(ProviderNotConfiguredError) as exc:
            prov.create_payment({"order_ref": "X", "amount_minor": 1, "currency": "VND"})
        assert exc.value.provider == name and exc.value.missing_env == required
        assert exc.value.http_status == 503
    # webhook endpoint for a real provider is blocked before touching the DB
    with pytest.raises(ProviderNotConfiguredError) as exc:
        payments.handle_provider_callback("vnpay", {"provider": "vnpay"}, now=NOW)
    assert "VNPAY_TMN_CODE" in exc.value.missing_env
    with pytest.raises(ValidationError) as exc:
        get_provider("unknownpay")
    assert exc.value.code == "unknown_provider"
    assert count("provider_events") == 0
    # partial env still lists the remaining blockers; full env still refuses live calls
    monkeypatch.setenv("VNPAY_TMN_CODE", "synthetic-value")
    with pytest.raises(ProviderNotConfiguredError) as exc:
        get_provider("vnpay").create_payment({})
    assert exc.value.missing_env == ["VNPAY_HASH_SECRET", "VNPAY_SANDBOX_URL"]
    monkeypatch.setenv("VNPAY_HASH_SECRET", "synthetic-value")
    monkeypatch.setenv("VNPAY_SANDBOX_URL", "https://sandbox.invalid")
    with pytest.raises(ProviderNotConfiguredError) as exc:
        get_provider("vnpay").create_payment({})
    assert "intentionally not implemented" in exc.value.missing_env[0]


def test_checkout_rejects_unknown_plan_and_bad_inputs():
    ctx = new_org("org_a")
    with pytest.raises(ValidationError) as exc:
        payments.create_checkout(ctx["owner"], "no_such_plan", "purchase", idempotency_key="x", now=NOW)
    assert exc.value.code == "plan_not_found"
    with pytest.raises(ValidationError) as exc:
        payments.create_checkout(ctx["owner"], "base_standard", "downgrade", idempotency_key="x", now=NOW)
    assert exc.value.code == "invalid_purpose"
    with pytest.raises(ValidationError) as exc:
        payments.create_checkout(ctx["owner"], "base_standard", "purchase", billing_periods=0,
                                 idempotency_key="x", now=NOW)
    assert exc.value.code == "invalid_billing_periods"
    with pytest.raises(ValidationError) as exc:
        payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="x" * 200, now=NOW)
    assert exc.value.code == "invalid_idempotency_key"
