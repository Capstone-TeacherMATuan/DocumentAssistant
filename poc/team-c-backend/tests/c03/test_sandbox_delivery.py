"""Synthetic signed wire regression, distinct from the live checkout evidence."""
import base64
import json
from datetime import datetime, timezone
import time
from urllib.parse import urlencode

import pytest

from c03 import mailbox_client, payments, sandbox_refunds
from c03.errors import C03Error, CallbackRejected
from c03.payment_wire import delivery_signature, digest
from c03.sandbox import MoMoProvider, vn_date
from helpers import new_org


def test_vnpay_signed_delivery_binds_transaction_and_applies_once(monkeypatch):
    values={"PAYMENT_ENV":"sandbox","VNPAY_TMN_CODE":"FIXTURE","VNPAY_HASH_SECRET":"offline-fixture-secret",
            "VNPAY_PAYMENT_URL":"https://sandbox.vnpayment.vn/paymentv2/vpcpay.html",
            "VNPAY_RETURN_URL":"http://localhost/return","MAILBOX_APP_ID":"offline-c03",
            "MAILBOX_VNPAY_ROUTE_ID":"fixture-route","MAILBOX_WEBHOOK_SECRET":"offline-mailbox-secret"}
    for name,value in values.items():
        monkeypatch.setenv(name,value)
    calls=[]
    monkeypatch.setattr(mailbox_client,"register_order",lambda payment: calls.append(payment["id"]))
    actor=new_org("signed_fixture")["owner"]
    order=payments.create_checkout(actor,"base_standard",provider_name="vnpay")
    assert len(calls)==1 and order["status"]=="pending"

    def envelope(amount, route="fixture-route"):
        fields=dict(vnp_TmnCode="FIXTURE",vnp_TxnRef=order["provider_order_ref"],vnp_Amount=amount*100,
                    vnp_ResponseCode="00",vnp_TransactionStatus="00",vnp_TransactionNo="321",
                    vnp_PayDate=vn_date(datetime.now(timezone.utc)))
        query=urlencode(sorted(fields.items()))
        wire=(query+"&vnp_SecureHash="+digest(values["VNPAY_HASH_SECRET"],query,"sha512")).encode()
        body=json.dumps(dict(app_id="offline-c03",provider="vnpay",merchant="FIXTURE",route_id=route,
                             order_ref=order["provider_order_ref"],internal_order=order["id"],
                             query_b64=base64.b64encode(wire).decode(),body_b64="")).encode()
        stamp=str(int(time.time()))
        return body,stamp,delivery_signature(values["MAILBOX_WEBHOOK_SECRET"],stamp,body)

    with pytest.raises(C03Error,match="invalid Mailbox"):
        mailbox_client.handle(*envelope(order["amount_minor"],"wrong"))
    with pytest.raises(CallbackRejected,match="amount_mismatch"):
        mailbox_client.handle(*envelope(order["amount_minor"]+1))
    assert payments.get_payment(actor,order["id"])["status"]=="pending"
    assert mailbox_client.handle(*envelope(order["amount_minor"]))["payment_status"]=="confirmed"
    assert mailbox_client.handle(*envelope(order["amount_minor"]))["outcome"]=="duplicate"


def test_sandbox_refund_reserves_once_and_posts_revenue_only_after_query(monkeypatch):
    values={"PAYMENT_ENV":"sandbox","C03_ENABLE_SANDBOX_REFUND":"1","MOMO_PARTNER_CODE":"FIXTURE",
            "MOMO_ACCESS_KEY":"offline-access","MOMO_SECRET_KEY":"offline-secret",
            "MOMO_CREATE_URL":"https://test-payment.momo.vn/v2/gateway/api/create",
            "MOMO_REDIRECT_URL":"http://localhost/return","MOMO_IPN_URL":"https://fixture.example/hook"}
    for name,value in values.items():
        monkeypatch.setenv(name,value)
    monkeypatch.setattr(mailbox_client,"register_order",lambda _:"https://fixture.example/hook")
    monkeypatch.setattr(MoMoProvider,"create_payment",lambda *_:"https://test-payment.momo.vn/fixture")
    submissions=[]
    monkeypatch.setattr(MoMoProvider,"refund",lambda _,order,ref,amount,reason:submissions.append((ref,amount)))
    actor=new_org("refund_fixture")["owner"]
    order=payments.create_checkout(actor,"base_standard",provider_name="momo")
    stamp=datetime.now(timezone.utc)
    payments.apply_sandbox_event("momo",dict(provider="momo",order_ref=order["provider_order_ref"],
        txn_ref="5500",amount_minor=order["amount_minor"],currency="VND",status="succeeded",
        paid_at=stamp,event_time=stamp),"offline-fixture")
    first=sandbox_refunds.request(actor,order["id"],10000,"fixture","test-refund-one")
    repeat=sandbox_refunds.request(actor,order["id"],10000,"fixture","test-refund-one")
    assert first["id"]==repeat["id"] and len(submissions)==1
    assert payments.get_payment(actor,order["id"])["status"]=="confirmed"
    monkeypatch.setattr(MoMoProvider,"query_refund",lambda _,order,ref:{"partnerCode":"FIXTURE",
                       "refundTrans":[{"orderId":ref,"amount":10000,"resultCode":0}]})
    assert sandbox_refunds.query(actor,order["id"],first["id"])["status"]=="refunded"
    assert sandbox_refunds.query(actor,order["id"],first["id"])["status"]=="refunded"
    assert payments.revenue_report(actor)["refunded_minor"]==10000
