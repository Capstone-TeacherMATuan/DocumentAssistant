"""Minimal HTTP layer for C03 (FastAPI). Identity is the C02 fixture header
`X-Actor-Id`; there is NO real authentication here (explicit substitute).
"""

from __future__ import annotations

from typing import Any

from fastapi import Body, FastAPI, Header, Query, Request, status
from fastapi.responses import JSONResponse
from fastapi.responses import PlainTextResponse, RedirectResponse
from pydantic import BaseModel, Field

from . import db, debts, entitlements, payments
from .common import expire_due_subscriptions, get_actor, now_utc, require_org_admin, to_dict
from .errors import AccessDeniedError, C03Error

app = FastAPI(title="DocumentAssistant C03 PoC (local mock payments only)", version="0.1.0")


@app.exception_handler(C03Error)
async def c03_error_handler(_request: Request, exc: C03Error):
    payload = exc.to_dict()
    if hasattr(exc, "reason"):
        payload["error"]["reason"] = exc.reason
    if hasattr(exc, "missing_env"):
        payload["error"]["missing_env"] = exc.missing_env
    if hasattr(exc, "provider"):
        payload["error"]["provider"] = exc.provider
    return JSONResponse(status_code=exc.http_status, content=to_dict(payload))


def _actor(actor_id: str | None) -> str:
    if not actor_id:
        raise AccessDeniedError("X-Actor-Id header is required (C02 fixture identity)", code="actor_required")
    return actor_id


def _admin_org(actor_id: str | None) -> str:
    resolved_actor_id = _actor(actor_id)

    def op(cur):
        actor = get_actor(cur, resolved_actor_id)
        require_org_admin(actor)
        return actor["org_id"]

    return db.run_tx(op)


class CheckoutBody(BaseModel):
    plan_code: str
    provider: str = "mock"
    purpose: str = "purchase"
    billing_periods: int = 1
    idempotency_key: str | None = None
    offer_code: str | None = None
    subscription_id: str | None = None


class RefundBody(BaseModel):
    reason: str
    amount_minor: int | None = None


class MemberBody(BaseModel):
    member_id: str
    member_role: str = "member"


class ObjectBody(BaseModel):
    object_key: str
    size_bytes: int


class ReleaseBody(BaseModel):
    object_key: str


class AiBody(BaseModel):
    feature: str
    units: int = 1
    idempotency_key: str


class LimitsBody(BaseModel):
    seat_limit: int | None = None
    storage_limit_bytes: int | None = None


class ProofBody(BaseModel):
    proof_ref: str
    note: str = ""


class RejectBody(BaseModel):
    reason: str


class DebtBody(BaseModel):
    debtor_org_id: str
    debtor_actor_id: str | None = None
    amount_minor: int
    currency: str = "VND"
    description: str
    due_date: str


@app.get("/healthz")
def healthz():
    def op(cur):
        cur.execute("SELECT 1 AS ok")
        return {"status": "ok", "db": int(cur.fetchone()["ok"]) == 1}
    return db.run_tx(op)


SANDBOX_RESULT_MESSAGES = {
    "success": "Thanh toán thành công. Bạn có thể quay lại DocumentAssistant để xem trạng thái gói.",
    "failure": "Thanh toán không thành công. Hãy quay lại DocumentAssistant để kiểm tra đơn trước khi thử lại.",
    "pending": "Đang xác minh kết quả thanh toán. Hãy kiểm tra lại trạng thái đơn trong DocumentAssistant.",
}
SANDBOX_RESULT_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


@app.get("/return", include_in_schema=False)
@app.get("/sandbox/return")
def sandbox_return(request: Request):
    pairs = request.query_params.multi_items()
    fields = dict(pairs)
    stage = "pending"
    if len(request.scope["query_string"]) <= 8192 and len(fields) == len(pairs):
        stage = payments.sandbox_browser_stage(fields)
    return RedirectResponse(f"/sandbox/result/{stage}", status_code=303, headers=SANDBOX_RESULT_HEADERS)


@app.get("/sandbox/result/{stage}", response_class=PlainTextResponse)
def sandbox_result(stage: str):
    message = SANDBOX_RESULT_MESSAGES.get(stage)
    if message is None:
        return PlainTextResponse("Không tìm thấy trang kết quả.", status_code=404, headers=SANDBOX_RESULT_HEADERS)
    return PlainTextResponse(message, headers=SANDBOX_RESULT_HEADERS)


@app.get("/plans")
def list_plans():
    def op(cur):
        cur.execute("SELECT code, name, tier, price_minor, currency, duration_days, seat_limit, storage_limit_bytes, "
                    "ai_limits, restricted_features FROM plans WHERE is_active ORDER BY price_minor")
        return [to_dict(r) for r in cur.fetchall()]
    return db.run_tx(op)


@app.post("/checkout", status_code=status.HTTP_201_CREATED)
def checkout(body: CheckoutBody, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return payments.create_checkout(
        _actor(x_actor_id), body.plan_code, body.purpose,
        billing_periods=body.billing_periods, idempotency_key=body.idempotency_key,
        offer_code=body.offer_code, subscription_id=body.subscription_id, provider_name=body.provider,
    )


@app.post("/webhooks/{provider}")
async def webhook(provider: str, request: Request):
    try:
        payload = await request.json()
    except Exception:
        raise C03Error("webhook body must be JSON", code="invalid_payload", http_status=400)
    result = payments.handle_provider_callback(provider, payload)
    return result


@app.post("/integrations/mailbox")
async def mailbox_delivery(request: Request):
    import os
    from starlette.concurrency import run_in_threadpool
    from .mailbox_client import handle
    if os.getenv("MAILBOX_DELIVERY_MODE","pull")!="push":
        raise C03Error("push delivery disabled",code="push_disabled",http_status=404)
    body=bytearray()
    async for chunk in request.stream():
        if len(body)+len(chunk)>200000:
            raise C03Error("delivery too large",code="delivery_too_large",http_status=413)
        body.extend(chunk)
    return await run_in_threadpool(handle,bytes(body),request.headers.get("x-mailbox-timestamp"),
                                   request.headers.get("x-mailbox-signature"))


@app.post("/payments/{payment_id}/reconcile")
def reconcile_payment(payment_id: str, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return payments.reconcile_sandbox(_actor(x_actor_id),payment_id)


class SandboxRefundBody(BaseModel):
    amount_minor: int
    reason: str
    idempotency_key: str


@app.post("/payments/{payment_id}/sandbox-refunds",status_code=202)
def sandbox_refund(payment_id: str, body: SandboxRefundBody, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    from . import sandbox_refunds
    return sandbox_refunds.request(_actor(x_actor_id),payment_id,body.amount_minor,body.reason,body.idempotency_key)


@app.post("/payments/{payment_id}/sandbox-refunds/{refund_id}/reconcile")
def sandbox_refund_query(payment_id: str, refund_id: str, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    from . import sandbox_refunds
    return sandbox_refunds.query(_actor(x_actor_id),payment_id,refund_id)


@app.get("/payments")
def list_payments(x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return payments.list_payments(_actor(x_actor_id))


@app.get("/payments/{payment_id}")
def get_payment(payment_id: str, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return payments.get_payment(_actor(x_actor_id), payment_id)


@app.post("/payments/{payment_id}/refund")
def refund_payment(payment_id: str, body: RefundBody, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return payments.request_refund(_actor(x_actor_id), payment_id, body.reason, amount_minor=body.amount_minor)


@app.post("/payments/{payment_id}/invoice")
def invoice_payment(payment_id: str, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return payments.issue_invoice(_actor(x_actor_id), payment_id)


@app.get("/revenue")
def revenue(x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return payments.revenue_report(_actor(x_actor_id))


@app.post("/reconciliation/mock")
def reconcile(x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return payments.reconcile_mock(org_id=_admin_org(x_actor_id))


@app.post("/internal/expire")
def run_expiry(x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    org_id = _admin_org(x_actor_id)
    now = now_utc()
    return {"expired_subscriptions": expire_due_subscriptions(now, org_id=org_id),
            **payments.expire_stale_payments(now, org_id=org_id)}


@app.get("/entitlements")
def get_entitlements(x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return entitlements.get_entitlements(_actor(x_actor_id))


@app.get("/features/{feature}")
def get_feature(feature: str, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return entitlements.check_feature(_actor(x_actor_id), feature)


@app.post("/members", status_code=status.HTTP_201_CREATED)
def add_member(body: MemberBody, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return entitlements.add_member(_actor(x_actor_id), body.member_id, body.member_role)


@app.delete("/members/{member_id}")
def remove_member(member_id: str, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return entitlements.remove_member(_actor(x_actor_id), member_id)


@app.post("/storage/objects", status_code=status.HTTP_201_CREATED)
def upload_object(body: ObjectBody, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return entitlements.upload_object(_actor(x_actor_id), body.object_key, body.size_bytes)


@app.post("/storage/objects/release")
def release_object(body: ReleaseBody, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return entitlements.release_object(_actor(x_actor_id), body.object_key)


@app.post("/ai/consume")
def consume_ai(body: AiBody, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return entitlements.consume_ai(_actor(x_actor_id), body.feature, units=body.units, idempotency_key=body.idempotency_key)


@app.post("/admin/limits")
def admin_limits(body: LimitsBody, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return entitlements.admin_set_limits(
        _actor(x_actor_id), seat_limit=body.seat_limit, storage_limit_bytes=body.storage_limit_bytes
    )


@app.post("/debts", status_code=status.HTTP_201_CREATED)
def create_debt(body: DebtBody, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return debts.create_debt(
        _actor(x_actor_id), body.debtor_org_id, body.amount_minor, body.currency, body.description, body.due_date,
        debtor_actor_id=body.debtor_actor_id,
    )


@app.get("/debts")
def list_debts(x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return debts.list_debts(_actor(x_actor_id))


@app.get("/debts/{debt_id}")
def get_debt(debt_id: str, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return debts.get_debt(_actor(x_actor_id), debt_id)


@app.post("/debts/{debt_id}/proof")
def submit_proof(debt_id: str, body: ProofBody, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return debts.submit_proof(_actor(x_actor_id), debt_id, body.proof_ref, body.note)


@app.post("/debts/{debt_id}/confirm")
def confirm_debt(debt_id: str, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return debts.confirm_debt(_actor(x_actor_id), debt_id)


@app.post("/debts/{debt_id}/reject")
def reject_debt(debt_id: str, body: RejectBody, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return debts.reject_debt(_actor(x_actor_id), debt_id, body.reason)


@app.post("/debts/{debt_id}/cancel")
def cancel_debt(debt_id: str, x_actor_id: str | None = Header(default=None, alias="X-Actor-Id")):
    return debts.cancel_debt(_actor(x_actor_id), debt_id)


@app.get("/reminders/due")
def reminders_due(
    today: str | None = Query(default=None),
    x_actor_id: str | None = Header(default=None, alias="X-Actor-Id"),
):
    return debts.due_reminders(today, actor_id=_actor(x_actor_id))
