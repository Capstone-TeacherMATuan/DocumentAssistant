"""Sandbox-only refunds. Reserve amount before requesting; settle after query."""
import os
import re
import uuid

from . import db
from .common import FINANCE_ROLES, as_uuid, get_actor, is_org_admin, to_dict
from .errors import AccessDeniedError, DuplicateError, InvalidStateError, NotFoundError, ValidationError
from .sandbox import SANDBOX_PROVIDERS, VN, utcnow


def payment_context(cur, actor_id, payment_id):
    actor=get_actor(cur,actor_id)
    if not (is_org_admin(actor) or actor["role"] in FINANCE_ROLES):
        raise AccessDeniedError("finance role required")
    cur.execute("""SELECT p.*,c.provider_txn_ref FROM payments p
                JOIN payment_confirmations c ON c.payment_id=p.id
                WHERE p.id=%s AND p.org_id=%s FOR UPDATE OF p""",(payment_id,actor["org_id"]))
    row=cur.fetchone()
    if not row or row["provider"] not in SANDBOX_PROVIDERS:
        raise NotFoundError("confirmed sandbox payment not found")
    order=dict(row)
    provider=SANDBOX_PROVIDERS[order["provider"]]()
    if provider.merchant!=order["provider_merchant"]:
        raise InvalidStateError("merchant configuration changed",code="merchant_mismatch")
    return order,provider


def request(actor_id,payment_id,amount,reason,key):
    if os.getenv("C03_ENABLE_SANDBOX_REFUND")!="1":
        raise InvalidStateError("sandbox refund disabled",code="sandbox_refund_disabled")
    pid=as_uuid(payment_id,"payment_id")
    if not isinstance(key,str) or not re.fullmatch(r"[A-Za-z0-9._-]{8,100}",key):
        raise ValidationError("refund idempotency key is required")
    if type(amount) is not int or amount<=0 or not isinstance(reason,str) or not 1<=len(reason.strip())<=100:
        raise ValidationError("positive amount and reason of 1..100 characters required")

    def reserve(cur):
        order,provider=payment_context(cur,actor_id,pid)
        cur.execute("SELECT * FROM refunds WHERE payment_id=%s AND sandbox_key=%s",(pid,key))
        previous=cur.fetchone()
        if previous:
            if previous["amount_minor"]!=amount or previous["reason"]!=reason.strip():
                raise DuplicateError("refund idempotency conflict")
            return order,provider,dict(previous),False
        cur.execute("""SELECT COALESCE(sum(amount_minor),0) AS total FROM refunds WHERE payment_id=%s
                     AND status IN ('requested','refunded')""",(pid,))
        if amount+cur.fetchone()["total"]>order["amount_minor"]:
            raise ValidationError("refund exceeds available amount",code="refund_exceeds_payment")
        reference=uuid.uuid4().hex
        if provider.name=="zalopay":
            reference=f"{utcnow().astimezone(VN):%y%m%d}_{provider.merchant}_{reference[:20]}"
        cur.execute("""INSERT INTO refunds(payment_id,org_id,amount_minor,reason,status,provider_refund_ref,
                    requested_by,sandbox_key) VALUES(%s,%s,%s,%s,'requested',%s,%s,%s) RETURNING *""",
                    (pid,order["org_id"],amount,reason.strip(),reference,actor_id,key))
        return order,provider,dict(cur.fetchone()),True

    order,provider,reservation,is_new=db.run_tx(reserve)
    # Retain the reservation on ambiguous transport errors. Never resubmit on retry.
    if is_new:
        provider.refund(order,reservation["provider_refund_ref"],amount,reason.strip())
    return to_dict(reservation)


def query(actor_id,payment_id,refund_id):
    pid=as_uuid(payment_id,"payment_id")
    rid=as_uuid(refund_id,"refund_id")

    def lookup(cur):
        order,provider=payment_context(cur,actor_id,pid)
        cur.execute("SELECT * FROM refunds WHERE payment_id=%s AND id=%s AND sandbox_key IS NOT NULL",(pid,rid))
        refund=cur.fetchone()
        if not refund:
            raise NotFoundError("sandbox refund request not found")
        return order,provider,dict(refund)
    order,provider,refund=db.run_tx(lookup)
    if refund["status"]!="requested":
        return to_dict(refund)
    if provider.name=="vnpay":
        return dict(to_dict(refund),reconciliation="merchant_portal_required")
    reply=provider.query_refund(order,refund["provider_refund_ref"])
    if provider.name=="momo":
        matching=next((entry for entry in (reply.get("refundTrans") or []) if
                       entry.get("orderId")==refund["provider_refund_ref"] and
                       str(entry.get("amount"))==str(refund["amount_minor"])),{})
        settled=(reply.get("partnerCode")==provider.merchant and str(matching.get("resultCode"))=="0")
    else:
        settled=str(reply.get("return_code"))=="1"
    if not settled:
        return dict(to_dict(refund),reconciliation="unconfirmed")

    def apply(cur):
        current,_provider=payment_context(cur,actor_id,pid)
        cur.execute("""UPDATE refunds SET status='refunded' WHERE id=%s AND payment_id=%s
                     AND status='requested' RETURNING *""",(rid,pid))
        settled_refund=cur.fetchone()
        if not settled_refund:
            cur.execute("SELECT * FROM refunds WHERE id=%s",(rid,))
            return to_dict(cur.fetchone())
        cur.execute("""INSERT INTO revenue_entries(org_id,payment_id,refund_id,kind,amount_minor,currency)
                     VALUES(%s,%s,%s,'refund',%s,%s)""",
                     (current["org_id"],pid,rid,-settled_refund["amount_minor"],current["currency"]))
        cur.execute("SELECT sum(amount_minor) AS total FROM refunds WHERE payment_id=%s AND status='refunded'",(pid,))
        status="refunded" if cur.fetchone()["total"]>=current["amount_minor"] else "partially_refunded"
        cur.execute("UPDATE payments SET status=%s,updated_at=now() WHERE id=%s",(status,pid))
        return to_dict(settled_refund)
    return db.run_tx(apply)
