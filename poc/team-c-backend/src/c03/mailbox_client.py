"""Register sandbox ownership and consume authenticated, signed Mailbox deliveries."""
import argparse
import base64
import hashlib
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from . import db
from .errors import C03Error, CallbackRejected
from .payment_wire import authentic, delivery_signature, object_json
from .sandbox import NoRedirect, SANDBOX_PROVIDERS, utcnow


def config(key):
    value = os.getenv("MAILBOX_" + key)
    if not value:
        raise C03Error("missing MAILBOX_" + key, code="mailbox_unconfigured", http_status=503)
    return value


def call(path, data=None):
    base=config("BASE_URL").rstrip("/")
    target=urlsplit(base)
    valid = target.scheme=="https" or (target.scheme=="http" and target.hostname in {"localhost","127.0.0.1","::1"})
    if not valid or target.username or target.password or target.query or target.fragment:
        raise C03Error("invalid Mailbox base URL",code="mailbox_unconfigured",http_status=503)
    req=Request(base+path,data=None if data is None else json.dumps(data).encode(),
                headers={"Authorization":"Bearer "+config("API_KEY"),"X-Mailbox-App":config("APP_ID"),
                         "Content-Type":"application/json"})
    try:
        with build_opener(NoRedirect).open(req,timeout=10) as response:
            return json.loads(response.read(1048577))
    except HTTPError as exc:
        raise C03Error(f"Mailbox HTTP {exc.code}",code="mailbox_request_failed",http_status=502) from None
    except (URLError, OSError, ValueError):
        raise C03Error("Mailbox unavailable",code="mailbox_unavailable",http_status=503) from None


def register_order(order):
    provider=order["provider"]
    route=config(provider.upper()+"_ROUTE_ID")
    host=config("PUBLIC_URL").rstrip("/")
    parts=urlsplit(host)
    if parts.scheme!="https" or not parts.hostname or parts.username or parts.password or parts.path or parts.query or parts.fragment:
        raise C03Error("set an HTTPS Mailbox public origin",code="mailbox_unconfigured",http_status=503)
    call("/api/v1/transactions/register",{"route_id":route,"order_ref":order["provider_order_ref"],
         "internal_order":str(order["id"]),"amount_vnd":int(order["amount_minor"]),"currency":order["currency"]})
    return host + ("/webhooks/vnpay" if provider=="vnpay" else f"/webhooks/{provider}/{route}")


def handle(body, stamp, signature):
    from .payments import apply_sandbox_event

    try:
        valid=(len(body)<=200000 and isinstance(stamp,str) and stamp.isascii() and stamp.isdecimal() and len(stamp)==10
               and abs(int(time.time())-int(stamp))<=120 and authentic(delivery_signature(config("WEBHOOK_SECRET"),stamp,body),signature))
        if not valid:
            raise ValueError()
        event=object_json(body)
        if event["app_id"]!=config("APP_ID"):
            raise ValueError()
        provider=SANDBOX_PROVIDERS[event["provider"]]()
        if provider.merchant!=event["merchant"] or config(provider.name.upper()+"_ROUTE_ID")!=event["route_id"]:
            raise ValueError()
        raw_query=base64.b64decode(event["query_b64"],validate=True)
        raw_body=base64.b64decode(event["body_b64"],validate=True)
        norm=provider.callback(raw_query,raw_body,utcnow())
        if norm["order_ref"]!=event["order_ref"]:
            raise ValueError()
    except (ValueError,KeyError,TypeError,OverflowError):
        raise C03Error("invalid Mailbox delivery",code="invalid_mailbox_delivery",http_status=400) from None

    def find(cur):
        cur.execute("""SELECT id FROM payments WHERE provider=%s AND provider_order_ref=%s AND provider_merchant=%s""",
                    (provider.name,norm["order_ref"],provider.merchant))
        row=cur.fetchone()
        return row and str(row["id"])
    if db.run_tx(find)!=event["internal_order"]:
        raise C03Error("Mailbox ownership does not match payment",code="mailbox_ownership_mismatch",http_status=409)
    try:
        return apply_sandbox_event(provider.name,norm,hashlib.sha256(raw_query+b"\x00"+raw_body).hexdigest())
    except CallbackRejected as exc:
        if exc.reason != "duplicate_payment":
            raise
        return {"outcome":"duplicate"}


def pull_once():
    processed=errors=0
    for delivery in call("/api/v1/events/claim",{}):
        try:
            handle(base64.b64decode(delivery["envelope_b64"],validate=True),delivery["timestamp"],delivery["signature"])
            call(f"/api/v1/events/{delivery['id']}/ack",{"lease":delivery["lease"]})
            processed+=1
        except (ValueError,KeyError,C03Error):
            errors+=1
    return {"processed":processed,"errors":errors}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--once",action="store_true")
    args=parser.parse_args()
    if os.getenv("MAILBOX_DELIVERY_MODE","pull")!="pull":
        raise SystemExit("MAILBOX_DELIVERY_MODE must be pull to run this worker")
    while True:
        try:
            report=pull_once()
        except C03Error as exc:
            report={"error":exc.code}
        if args.once or report.get("processed") or report.get("errors") or report.get("error"):
            print(json.dumps(report),flush=True)
        if args.once:
            return
        time.sleep(3 if not report.get("error") else 10)


if __name__=="__main__":
    main()
