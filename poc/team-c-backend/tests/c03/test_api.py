"""HTTP layer tests through FastAPI TestClient (real clock, local mock only)."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from c03.api import app
from c03.providers import build_mock_callback, sign_mock_payload
from helpers import new_org, payment_row

client = TestClient(app)


def h(actor_id: str) -> dict:
    return {"X-Actor-Id": actor_id}


def signed_payload(payment_id, event_id, txn_ref, **overrides):
    now = datetime.now(timezone.utc)
    payload = build_mock_callback(payment_row(payment_id), event_id=event_id, txn_ref=txn_ref, paid_at=now, event_time=now)
    payload.update(overrides)
    return payload


def test_health_and_plans_public():
    r = client.get("/healthz")
    assert r.status_code == 200 and r.json() == {"status": "ok", "db": True}
    r = client.get("/plans")
    assert r.status_code == 200
    codes = {p["code"] for p in r.json()}
    assert {"base_standard", "extended_pro"} <= codes


def test_missing_actor_header_is_rejected():
    r = client.get("/payments")
    assert r.status_code == 403 and r.json()["error"]["code"] == "actor_required"
    r = client.post("/checkout", json={"plan_code": "base_standard"})
    assert r.status_code == 403


def test_http_purchase_webhook_entitlement_invoice_refund_flow():
    ctx = new_org("api_org_a")
    r = client.post(
        "/checkout",
        json={"plan_code": "extended_pro", "purpose": "purchase", "idempotency_key": "api-1"},
        headers=h(ctx["owner"]),
    )
    assert r.status_code == 201, r.text
    checkout = r.json()
    assert checkout["status"] == "pending" and checkout["amount_minor"] == 899000 and checkout["mock_only"] is True
    pid = checkout["id"]
    # entitlements not active before confirmation
    r = client.get("/entitlements", headers=h(ctx["owner"]))
    assert r.status_code == 200 and r.json()["active"] is False
    # bad signature
    payload = signed_payload(pid, "api-evt-1", "API-TXN-1")
    payload["signature"] = "f" * 64
    r = client.post("/webhooks/mock", json=payload)
    assert r.status_code == 400 and r.json()["error"]["code"] == "signature_invalid"
    # valid callback
    payload = signed_payload(pid, "api-evt-1", "API-TXN-1")
    r = client.post("/webhooks/mock", json=payload)
    assert r.status_code == 200 and r.json()["outcome"] == "applied" and r.json()["payment_status"] == "confirmed"
    # duplicate delivery is a no-op
    r = client.post("/webhooks/mock", json=payload)
    assert r.status_code == 200 and r.json()["outcome"] == "duplicate"
    # a second event for the already-confirmed payment is rejected as duplicate_payment (no double activation)
    dup = signed_payload(pid, "api-evt-2", "API-TXN-2")
    r = client.post("/webhooks/mock", json=dup)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "callback_rejected" and r.json()["error"]["reason"] == "duplicate_payment"
    # wrong amount with valid signature on a pending payment is rejected as amount_mismatch
    ctx_bad = new_org("api_org_bad")
    rb = client.post("/checkout", json={"plan_code": "base_standard"}, headers=h(ctx_bad["owner"]))
    bad_pid = rb.json()["id"]
    bad = signed_payload(bad_pid, "api-evt-wrong", "API-TXN-WRONG", amount_minor=1)
    bad["signature"] = sign_mock_payload(bad)
    r = client.post("/webhooks/mock", json=bad)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "callback_rejected" and r.json()["error"]["reason"] == "amount_mismatch"
    assert client.get("/entitlements", headers=h(ctx_bad["owner"])).json()["active"] is False
    # real providers are blocked with 503 and exact missing env names
    r = client.post("/webhooks/vnpay", json={"provider": "vnpay"})
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "provider_not_configured"
    assert "VNPAY_TMN_CODE" in r.json()["error"]["missing_env"]

    r = client.get("/entitlements", headers=h(ctx["owner"]))
    ent = r.json()
    assert ent["active"] is True and ent["plan_code"] == "extended_pro"
    assert ent["seats"] == {"used": 0, "limit": 20, "remaining": 20}
    # restricted feature allowed on extended plan
    r = client.get("/features/audit_export", headers=h(ctx["owner"]))
    assert r.status_code == 200 and r.json()["allowed"] is True
    # member addition + AI consumption
    r = client.post("/members", json={"member_id": "api-emp-1"}, headers=h(ctx["owner"]))
    assert r.status_code == 201 and r.json()["seats_used"] == 1
    r = client.post("/members", json={"member_id": "api-emp-1"}, headers=h(ctx["member"]))
    assert r.status_code == 403 and r.json()["error"]["code"] == "admin_required"
    r = client.post("/ai/consume", json={"feature": "summarize", "units": 2, "idempotency_key": "api-ai-1"}, headers=h(ctx["member"]))
    assert r.status_code == 200 and r.json()["used_units"] == 2
    r = client.post("/ai/consume", json={"feature": "summarize", "units": 2, "idempotency_key": "api-ai-1"}, headers=h(ctx["member"]))
    assert r.status_code == 200 and r.json()["replayed"] is True and r.json()["used_units"] == 2
    # storage
    r = client.post("/storage/objects", json={"object_key": "api/a.pdf", "size_bytes": 1024}, headers=h(ctx["owner"]))
    assert r.status_code == 201 and r.json()["storage_used_bytes"] == 1024
    r = client.post("/storage/objects/release", json={"object_key": "api/a.pdf"}, headers=h(ctx["owner"]))
    assert r.status_code == 200 and r.json()["storage_used_bytes"] == 0

    # payment history, invoice, refund, revenue
    r = client.get("/payments", headers=h(ctx["owner"]))
    assert r.status_code == 200 and len(r.json()) == 1 and r.json()[0]["status"] == "confirmed"
    r = client.post(f"/payments/{pid}/invoice", headers=h(ctx["owner"]))
    assert r.status_code == 200 and r.json()["invoice_number"].startswith("INV-")
    r = client.post(f"/payments/{pid}/refund", json={"reason": "synthetic partial", "amount_minor": 100000}, headers=h(ctx["owner"]))
    assert r.status_code == 200 and r.json()["payment_status"] == "partially_refunded"
    r = client.get("/revenue", headers=h(ctx["owner"]))
    assert r.json()["confirmed_minor"] == 899000 and r.json()["refunded_minor"] == 100000 and r.json()["net_minor"] == 799000
    r = client.post("/reconciliation/mock", headers=h(ctx["owner"]))
    assert r.status_code == 200 and r.json()["internal_clean"] is True
    other = new_org("api_reconcile_other")
    r = client.post("/reconciliation/mock", headers=h(other["owner"]))
    assert r.status_code == 200 and r.json()["local_confirmed_payments"] == 0
    assert r.json()["mock_ledger_entries"] == 0 and r.json()["missing_provider"] == []
    assert client.post("/internal/expire").status_code == 403
    r = client.post("/internal/expire", headers=h(ctx["owner"]))
    assert r.status_code == 200


def test_http_ai_limit_and_feature_denial_on_base_plan():
    ctx = new_org("api_org_b")
    r = client.post("/checkout", json={"plan_code": "base_standard"}, headers=h(ctx["owner"]))
    pid = r.json()["id"]
    assert client.post("/webhooks/mock", json=signed_payload(pid, "b-evt-1", "B-TXN-1")).status_code == 200
    r = client.get("/features/audit_export", headers=h(ctx["owner"]))
    assert r.status_code == 403 and r.json()["error"]["code"] == "feature_not_entitled"
    r = client.post("/ai/consume", json={"feature": "extract", "units": 6, "idempotency_key": "b-ai-1"}, headers=h(ctx["owner"]))
    assert r.status_code == 409 and r.json()["error"]["code"] == "ai_limit_exceeded"
    r = client.post("/admin/limits", json={"seat_limit": 2, "storage_limit_bytes": 10}, headers=h(ctx["owner"]))
    assert r.status_code == 200 and r.json()["seat_limit"] == 2 and r.json()["storage_limit_bytes"] == 10
    r = client.post("/members", json={"member_id": "api-b-1"}, headers=h(ctx["owner"]))
    r2 = client.post("/members", json={"member_id": "api-b-2"}, headers=h(ctx["owner"]))
    r3 = client.post("/members", json={"member_id": "api-b-3"}, headers=h(ctx["owner"]))
    assert r2.status_code == 201 and r3.status_code == 409 and r3.json()["error"]["code"] == "seat_limit_exceeded"
    r = client.post("/storage/objects", json={"object_key": "big.bin", "size_bytes": 11}, headers=h(ctx["owner"]))
    assert r.status_code == 409 and r.json()["error"]["code"] == "storage_limit_exceeded"
    r = client.post("/checkout", json={"plan_code": "base_plus"}, headers=h(ctx["member"]))
    assert r.status_code == 403


def test_http_debt_flow_privacy_and_reminders():
    c = new_org("api_cred")
    d = new_org("api_debt")
    o = new_org("api_other")
    r = client.post(
        "/debts",
        json={"debtor_org_id": d["org_id"], "amount_minor": 123000, "currency": "VND",
              "description": "Synthetic API debt", "due_date": "2027-01-10"},
        headers=h(c["creditor"]),
    )
    assert r.status_code == 201, r.text
    did = r.json()["id"]
    assert r.json()["status"] == "payment_pending" and len(r.json()["reminders"]) == 3
    # unrelated admin and same-org nonparty are concealed
    for actor in (o["admin"], c["member"], d["member"], c["admin"], d["admin"]):
        r = client.get(f"/debts/{did}", headers=h(actor))
        assert r.status_code == 404 and r.json()["error"]["code"] == "debt_not_found"
    # payable/receivable lists
    assert [x["id"] for x in client.get("/debts", headers=h(c["creditor"])).json()["receivable"]] == [did]
    assert [x["id"] for x in client.get("/debts", headers=h(d["debtor"])).json()["payable"]] == [did]
    # due reminders before confirmation
    assert client.get("/reminders/due?today=2027-01-15").status_code == 403
    for actor in (o["admin"], c["admin"], d["admin"]):
        assert client.get("/reminders/due?today=2027-01-15", headers=h(actor)).json() == []
    r = client.get("/reminders/due?today=2027-01-15", headers=h(c["creditor"]))
    assert r.status_code == 200 and {x["debt_id"] for x in r.json()} == {did}
    # non-synthetic proof refused
    r = client.post(f"/debts/{did}/proof", json={"proof_ref": "real-bank-slip.pdf"}, headers=h(d["debtor"]))
    assert r.status_code == 422 and r.json()["error"]["code"] == "synthetic_proof_required"
    r = client.post(f"/debts/{did}/proof", json={"proof_ref": "synthetic:api-proof-1", "note": "synthetic"}, headers=h(d["debtor"]))
    assert r.status_code == 200 and r.json()["status"] == "pending_confirmation"
    # debtor cannot confirm
    r = client.post(f"/debts/{did}/confirm", headers=h(d["debtor"]))
    assert r.status_code == 403 and r.json()["error"]["code"] == "creditor_only"
    # reject requires reason -> 422 from our validation, then resubmit
    r = client.post(f"/debts/{did}/reject", json={"reason": "   "}, headers=h(c["creditor"]))
    assert r.status_code == 422 and r.json()["error"]["code"] == "reason_required"
    r = client.post(f"/debts/{did}/reject", json={"reason": "synthetic slip unreadable"}, headers=h(c["creditor"]))
    assert r.status_code == 200 and r.json()["status"] == "payment_pending"
    r = client.post(f"/debts/{did}/proof", json={"proof_ref": "synthetic:api-proof-2"}, headers=h(d["debtor"]))
    assert r.status_code == 200 and r.json()["resubmission"] is True
    r = client.post(f"/debts/{did}/confirm", headers=h(c["creditor"]))
    assert r.status_code == 200 and r.json()["status"] == "confirmed"
    assert [p["status"] for p in r.json()["proofs"]] == ["rejected", "accepted"]
    # confirmation stopped reminders
    r = client.get("/reminders/due?today=2027-02-01", headers=h(d["debtor"]))
    assert r.status_code == 200 and r.json() == []
    r = client.post(f"/debts/{did}/confirm", headers=h(c["creditor"]))
    assert r.status_code == 409 and r.json()["error"]["code"] == "already_confirmed"
