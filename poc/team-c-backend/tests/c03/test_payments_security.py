"""Callback authentication, tampering, replay, duplicate and reconciliation tests."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from c03 import payments
from c03.errors import CallbackRejected, SignatureError, ValidationError
from c03.providers import sign_mock_payload, verify_mock_signature
from helpers import NOW, active_org, callback_for, count, deliver, new_org, rows


def pending_checkout(org_id: str = "org_a", plan_code: str = "base_standard") -> tuple[dict, dict]:
    ctx = new_org(org_id)
    out = payments.create_checkout(ctx["owner"], plan_code, "purchase", idempotency_key=f"pay-{org_id}", now=NOW)
    return ctx, out


def snapshot(org_id: str = "org_a") -> dict:
    return {
        "payments": rows("SELECT id, status, confirmed_at FROM payments WHERE org_id=%s ORDER BY created_at, id", (org_id,)),
        "subscriptions": rows("SELECT id, status, term_start, term_end FROM subscriptions WHERE org_id=%s ORDER BY created_at, id", (org_id,)),
        "confirmations": count("payment_confirmations"),
        "revenue": count("revenue_entries"),
        "entitlements": count("org_entitlements"),
        "events": count("provider_events"),
    }


def test_valid_signed_callback_is_applied():
    ctx, out = pending_checkout()
    payload = callback_for(out["id"], event_id="evt-valid", txn_ref="TXN-VALID-1", now=NOW)
    assert verify_mock_signature(payload) is True
    res = payments.handle_provider_callback("mock", payload, now=NOW)
    assert res["outcome"] == "applied" and res["payment_status"] == "confirmed"
    ev = rows("SELECT * FROM provider_events WHERE provider_event_id='evt-valid'")[0]
    assert ev["outcome"] == "applied" and ev["signature_valid"] is True and ev["payment_id"] == uuid.UUID(out["id"])


def test_bad_signature_changes_nothing():
    ctx, out = pending_checkout()
    before = snapshot()
    payload = callback_for(out["id"], event_id="evt-badsig")
    payload["signature"] = "0" * 64
    with pytest.raises(SignatureError) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.code == "signature_invalid"
    assert snapshot() == before
    # untrusted event_id is NOT consumed as a dedupe key; audit log records the attempt only
    assert count("provider_events") == 0
    audit = rows("SELECT * FROM audit_log WHERE action='webhook_signature_invalid'")
    assert len(audit) == 1 and audit[0]["org_id"] == "system"
    # the legitimate event with the same event_id can still be delivered afterwards
    good = callback_for(out["id"], event_id="evt-badsig")
    assert payments.handle_provider_callback("mock", good, now=NOW)["outcome"] == "applied"


def test_signature_missing_or_malformed_rejected():
    ctx, out = pending_checkout()
    before = snapshot()
    payload = callback_for(out["id"], event_id="evt-nosig")
    payload.pop("signature")
    with pytest.raises(ValidationError) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.code == "invalid_payload"
    payload = callback_for(out["id"], event_id="evt-shortsig")
    payload["signature"] = "abc"
    with pytest.raises(SignatureError):
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert snapshot() == before


def test_tampered_payload_after_signing_rejected():
    ctx, out = pending_checkout()
    before = snapshot()
    payload = callback_for(out["id"], event_id="evt-tamper-amount")
    payload["amount_minor"] = 1  # changed after signing
    with pytest.raises(SignatureError):
        payments.handle_provider_callback("mock", payload, now=NOW)
    payload2 = callback_for(out["id"], event_id="evt-tamper-order")
    payload2["order_ref"] = "MOCK-ORD-SOMEONEELSE"
    with pytest.raises(SignatureError):
        payments.handle_provider_callback("mock", payload2, now=NOW)
    payload3 = callback_for(out["id"], event_id="evt-tamper-txn")
    payload3["txn_ref"] = "TXN-OTHER"
    with pytest.raises(SignatureError):
        payments.handle_provider_callback("mock", payload3, now=NOW)
    assert snapshot() == before
    assert count("provider_events") == 0


def test_tampered_payload_with_recomputed_signature_wrong_amount_is_rejected_as_amount_mismatch():
    ctx, out = pending_checkout()
    before = snapshot()
    payload = callback_for(out["id"], event_id="evt-wrong-amount")
    payload["amount_minor"] = payload["amount_minor"] + 1000  # attacker re-signs with the local mock secret
    payload["signature"] = sign_mock_payload(payload)
    with pytest.raises(CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.reason == "amount_mismatch"
    after = snapshot()
    assert after["payments"] == before["payments"]  # still pending
    assert after["subscriptions"] == before["subscriptions"]
    assert after["confirmations"] == before["confirmations"]
    assert after["revenue"] == before["revenue"]
    assert after["entitlements"] == before["entitlements"]
    ev = rows("SELECT * FROM provider_events WHERE provider_event_id='evt-wrong-amount'")[0]
    assert ev["outcome"] == "rejected" and ev["reject_reason"] == "amount_mismatch" and ev["signature_valid"] is True
    # valid-auth wrong amount below the price too
    payload2 = callback_for(out["id"], event_id="evt-underpay")
    payload2["amount_minor"] = 1
    payload2["signature"] = sign_mock_payload(payload2)
    with pytest.raises(CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload2, now=NOW)
    assert exc.value.reason == "amount_mismatch"
    # payment can still be confirmed by a correct callback afterwards
    deliver(out["id"], event_id="evt-correct", now=NOW)
    assert count("revenue_entries") == 1


def test_currency_mismatch_is_rejected():
    ctx, out = pending_checkout()
    payload = callback_for(out["id"], event_id="evt-usd")
    payload["currency"] = "USD"
    payload["signature"] = sign_mock_payload(payload)
    with pytest.raises(CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.reason == "currency_mismatch"
    assert rows("SELECT status FROM payments WHERE id=%s", (out["id"],))[0]["status"] == "pending"
    assert count("revenue_entries") == 0


def test_unknown_order_and_invalid_txn_ref_rejected():
    ctx, out = pending_checkout()
    payload = callback_for(out["id"], event_id="evt-unknown")
    payload["order_ref"] = "MOCK-ORD-UNKNOWN00000000000"
    payload["signature"] = sign_mock_payload(payload)
    with pytest.raises(CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.reason == "unknown_order"
    payload2 = callback_for(out["id"], event_id="evt-badtxn")
    payload2["txn_ref"] = "bad txn ref!!"
    payload2["signature"] = sign_mock_payload(payload2)
    with pytest.raises(CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload2, now=NOW)
    assert exc.value.reason == "invalid_txn_ref"
    payload3 = callback_for(out["id"], event_id="evt-longtxn")
    payload3["txn_ref"] = "TXN/BAD/1"
    payload3["signature"] = sign_mock_payload(payload3)
    with pytest.raises(CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload3, now=NOW)
    assert exc.value.reason == "invalid_txn_ref"
    payload4 = callback_for(out["id"], event_id="evt-too-long")
    payload4["txn_ref"] = "T" * 129
    payload4["signature"] = sign_mock_payload(payload4)
    with pytest.raises(ValidationError) as exc:
        payments.handle_provider_callback("mock", payload4, now=NOW)
    assert exc.value.code == "invalid_payload"
    assert count("revenue_entries") == 0 and count("payment_confirmations") == 0
    rejected = rows("SELECT provider_event_id, reject_reason FROM provider_events WHERE outcome='rejected' ORDER BY id")
    assert [(r["provider_event_id"], r["reject_reason"]) for r in rejected] == [
        ("evt-unknown", "unknown_order"), ("evt-badtxn", "invalid_txn_ref"), ("evt-longtxn", "invalid_txn_ref"),
    ]


def test_txn_ref_reuse_across_payments_rejected():
    ctx_a, out_a = pending_checkout("org_a")
    ctx_b, out_b = pending_checkout("org_b")
    deliver(out_a["id"], event_id="evt-a", txn_ref="TXN-SHARED", now=NOW)
    payload = callback_for(out_b["id"], event_id="evt-b", txn_ref="TXN-SHARED", now=NOW)
    payload["signature"] = sign_mock_payload(payload)
    with pytest.raises(CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.reason == "txn_ref_conflict"
    assert rows("SELECT status FROM payments WHERE id=%s", (out_b["id"],))[0]["status"] == "pending"
    assert rows("SELECT status FROM payments WHERE id=%s", (out_a["id"],))[0]["status"] == "confirmed"
    assert count("payment_confirmations") == 1 and count("revenue_entries") == 1
    assert count("org_entitlements", "org_id='org_a'") == 1
    assert count("org_entitlements", "org_id='org_b'") == 0


def test_stale_and_future_timestamps_rejected_inside_replay_window():
    ctx, out = pending_checkout()
    payload = callback_for(out["id"], event_id="evt-stale", event_time=NOW - timedelta(seconds=301), now=NOW)
    payload["signature"] = sign_mock_payload(payload)
    with pytest.raises(CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.reason == "stale_event"
    payload_future = callback_for(out["id"], event_id="evt-future", event_time=NOW + timedelta(seconds=61), now=NOW)
    payload_future["signature"] = sign_mock_payload(payload_future)
    with pytest.raises(CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload_future, now=NOW)
    assert exc.value.reason == "stale_event"
    assert rows("SELECT status FROM payments WHERE id=%s", (out["id"],))[0]["status"] == "pending"
    # Just inside the window is accepted.
    payload_ok = callback_for(out["id"], event_id="evt-fresh", event_time=NOW - timedelta(seconds=299), now=NOW)
    res = payments.handle_provider_callback("mock", payload_ok, now=NOW)
    assert res["outcome"] == "applied"


def test_replay_window_is_configurable(monkeypatch):
    ctx, out = pending_checkout()
    monkeypatch.setenv("C03_REPLAY_WINDOW_SECONDS", "10")
    payload = callback_for(out["id"], event_id="evt-window", event_time=NOW - timedelta(seconds=11), now=NOW)
    with pytest.raises(CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.reason == "stale_event"


def test_duplicate_event_id_is_a_noop():
    ctx = active_org("org_a")
    pid = ctx["payment_id"]
    payload = callback_for(pid, event_id="evt-dup", txn_ref="TXN-DUP", now=NOW)
    # Build an "original" pending payment snapshot to replay against: first delivery already applied in active_org,
    # so use a fresh org for deterministic duplicate semantics.
    ctx2, out = pending_checkout("org_b")
    before_confirm = callback_for(out["id"], event_id="evt-dup-2", txn_ref="TXN-DUP-2", now=NOW)
    first = payments.handle_provider_callback("mock", before_confirm, now=NOW)
    assert first["outcome"] == "applied"
    state = snapshot("org_b")
    for _ in range(3):
        again = payments.handle_provider_callback("mock", before_confirm, now=NOW)
        assert again == {"outcome": "duplicate", "event_id": "evt-dup-2"}
    assert snapshot("org_b") == state
    assert count("revenue_entries", "org_id='org_b'") == 1
    assert count("provider_events", "provider_event_id='evt-dup-2'") == 1
    assert count("subscriptions", "org_id='org_b' AND status='active'") == 1


def test_duplicate_payment_with_new_event_id_rejected():
    ctx = active_org("org_a")
    state = snapshot("org_a")
    payload = callback_for(ctx["payment_id"], event_id="evt-other", txn_ref="TXN-OTHER", now=NOW)
    with pytest.raises(CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.reason == "duplicate_payment"
    assert snapshot("org_a")["payments"] == state["payments"]
    assert snapshot("org_a")["revenue"] == state["revenue"]
    assert snapshot("org_a")["confirmations"] == state["confirmations"]
    ev = rows("SELECT outcome, reject_reason FROM provider_events WHERE provider_event_id='evt-other'")[0]
    assert (ev["outcome"], ev["reject_reason"]) == ("rejected", "duplicate_payment")


def test_expired_payment_rejected_and_stale_payments_expired():
    ctx, out = pending_checkout()
    later = NOW + timedelta(minutes=16)
    payload = callback_for(out["id"], event_id="evt-expired", now=later)
    with pytest.raises(CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload, now=later)
    assert exc.value.reason == "payment_expired"
    assert rows("SELECT status FROM payments WHERE id=%s", (out["id"],))[0]["status"] == "pending"
    res = payments.expire_stale_payments(later)
    assert out["id"] in res["expired_payments"]
    assert rows("SELECT status FROM payments WHERE id=%s", (out["id"],))[0]["status"] == "expired"
    sub = rows("SELECT status FROM subscriptions WHERE org_id='org_a'")[0]
    assert sub["status"] == "cancelled"
    # further callback for the expired payment is rejected as invalid state
    payload2 = callback_for(out["id"], event_id="evt-expired-2", now=later)
    with pytest.raises(CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload2, now=later)
    assert exc.value.reason == "invalid_payment_state"
    assert count("revenue_entries") == 0


def test_fail_then_success_callback_is_rejected():
    ctx, out = pending_checkout()
    deliver(out["id"], event_id="evt-failed", now=NOW, status="failed")
    payload = callback_for(out["id"], event_id="evt-success-after-fail", now=NOW)
    with pytest.raises(CallbackRejected) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.reason == "invalid_payment_state"
    assert count("revenue_entries") == 0 and count("org_entitlements") == 0


def test_payload_shape_and_provider_validation():
    ctx, out = pending_checkout()
    with pytest.raises(ValidationError) as exc:
        payments.handle_provider_callback("mock", ["not", "a", "dict"], now=NOW)
    assert exc.value.code == "invalid_payload"
    payload = callback_for(out["id"], event_id="evt-shape")
    payload.pop("txn_ref")
    with pytest.raises(ValidationError) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.code == "invalid_payload"
    payload = callback_for(out["id"], event_id="evt-provider")
    payload["provider"] = "vnpay"
    with pytest.raises(ValidationError) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.code == "provider_mismatch"
    payload = callback_for(out["id"], event_id="evt-amount-type")
    payload["amount_minor"] = "199000"
    with pytest.raises(ValidationError) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.code == "invalid_payload"
    payload = callback_for(out["id"], event_id="evt-status")
    payload["status"] = "refunded"
    with pytest.raises(ValidationError) as exc:
        payments.handle_provider_callback("mock", payload, now=NOW)
    assert exc.value.code == "invalid_payload"
    assert count("revenue_entries") == 0 and count("provider_events") == 0


def test_reconciliation_mock_ledger_detects_differences():
    a = new_org("org_a")
    b = new_org("org_b")
    out_a = payments.create_checkout(a["owner"], "base_standard", "purchase", idempotency_key="rec-a", now=NOW)
    payload_a = callback_for(out_a["id"], event_id="evt-rec-a", txn_ref="TXN-REC-A", now=NOW)
    payments.record_mock_provider_txn(payload_a)
    payments.handle_provider_callback("mock", payload_a, now=NOW)
    out_b = payments.create_checkout(b["owner"], "base_standard", "purchase", idempotency_key="rec-b", now=NOW)
    payload_b = callback_for(out_b["id"], event_id="evt-rec-b", txn_ref="TXN-REC-B", now=NOW)
    payments.record_mock_provider_txn(payload_b)
    payments.handle_provider_callback("mock", payload_b, now=NOW)

    clean = payments.reconcile_mock(now=NOW)
    assert clean["clean"] is True and clean["internal_clean"] is True
    assert clean["mock_ledger_entries"] == 2 and clean["local_confirmed_payments"] == 2
    assert clean["missing_local"] == [] and clean["missing_provider"] == []

    # Provider ledger reports a successful transaction we never confirmed locally.
    ghost = {
        "provider": "mock", "event_id": "evt-ghost", "order_ref": "MOCK-ORD-GHOST0000000000000000",
        "txn_ref": "TXN-GHOST", "amount_minor": 199000, "currency": "VND", "status": "succeeded",
        "paid_at": NOW.isoformat(), "event_time": NOW.isoformat(),
    }
    ghost["signature"] = sign_mock_payload(ghost)
    payments.record_mock_provider_txn(ghost)
    # Tampered ledger write is refused
    tampered = dict(ghost, txn_ref="TXN-TAMPER", amount_minor=1)
    with pytest.raises(SignatureError):
        payments.record_mock_provider_txn(tampered)
    rep = payments.reconcile_mock(now=NOW)
    assert rep["clean"] is False and rep["internal_clean"] is True
    assert [m["provider_txn_ref"] for m in rep["missing_local"]] == ["TXN-GHOST"]
    assert rep["missing_provider"] == []

    # Local confirmation that has no ledger record at the provider.
    c = new_org("org_c")
    out_c = payments.create_checkout(c["owner"], "base_standard", "purchase", idempotency_key="rec-c", now=NOW)
    payments.handle_provider_callback("mock", callback_for(out_c["id"], event_id="evt-rec-c", txn_ref="TXN-REC-C", now=NOW), now=NOW)
    rep = payments.reconcile_mock(now=NOW)
    assert [m["provider_txn_ref"] for m in rep["missing_provider"]] == ["TXN-REC-C"]
    assert rep["internal_clean"] is True and rep["clean"] is False


def test_reconciliation_internal_invariant_confirmed_without_revenue():
    ctx = new_org("org_a")
    out = payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="bad-1", now=NOW)

    def corrupt(cur):
        # Simulates a bug that confirmed a payment without its revenue/activation rows.
        cur.execute(
            "UPDATE payments SET status='confirmed', confirmed_at=%s WHERE id=%s", (NOW, out["id"])
        )
        cur.execute(
            "INSERT INTO payment_confirmations (payment_id, provider, provider_txn_ref, confirmed_amount_minor, currency, "
            "paid_at, raw_payload_digest, signature_verified, confirmed_at) VALUES (%s,'mock','TXN-CORRUPT',199000,'VND',%s,'x',true,%s)",
            (out["id"], NOW, NOW),
        )
    from c03 import db
    db.run_tx(corrupt)
    rep = payments.reconcile_mock(now=NOW)
    assert out["id"] in rep["confirmed_without_revenue"]
    assert out["id"] in rep["confirmed_without_effect"]
    assert rep["internal_clean"] is False and rep["clean"] is False
