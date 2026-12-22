"""Explicit, non-pytest sandbox checkout/query probe. No payment is submitted."""
import argparse
from datetime import timedelta
import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import build_opener
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def load_environment():
    path = ROOT / "experiments/C03/.env"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip("'").strip('"'))


def run(name):
    from c03.errors import C03Error
    from c03.sandbox import NoRedirect, SANDBOX_PROVIDERS, utcnow

    parser=argparse.ArgumentParser()
    parser.add_argument("--private-url-file",type=Path,help="Absolute path outside the repository")
    args=parser.parse_args()
    output={"provider":name,"environment":"sandbox"}
    load_environment()
    try:
        provider=SANDBOX_PROVIDERS[name]()
        start=utcnow()
        order=dict(provider_order_ref=provider.reference(uuid.uuid4(),start),amount_minor=199000,
                   currency="VND",created_at=start,expires_at=start+timedelta(minutes=15))
        url=provider.create_payment(order)
        if name=="vnpay":
            try:
                with build_opener(NoRedirect).open(url,timeout=20) as response:
                    body=response.read(65536)
                    output["gateway_http"]=response.status
                    if b"PaymentMethod" not in body and b"payment" not in body.lower():
                        output["gateway_probe"]="response_requires_manual_review"
            except HTTPError as exc:
                output["gateway_http"]=exc.code
                redirect=urlsplit(exc.headers.get("Location",""))
                output["gateway_redirect_path"]=redirect.path
                if exc.code not in (301,302,303,307,308) or "error" in redirect.path.casefold():
                    print(json.dumps(dict(output,status="FAIL")))
                    return 1
            except (URLError,OSError):
                print(json.dumps(dict(output,status="BLOCKED",reason="sandbox_gateway_unreachable")))
                return 1
        if args.private_url_file:
            path=args.private_url_file.resolve()
            if path.is_relative_to(ROOT.parent.parent):
                parser.error("use a private path outside the repository")
            path.write_text(url,encoding="utf-8")
        output.update(status="PASS",checkout_host=urlsplit(url).hostname)
        try:
            output["query_status"]=provider.query_transaction(order)["status"]
        except (ValueError,KeyError,C03Error) as exc:
            output["query_status"]="provider_error"
            output["query_reason"]=exc.message if isinstance(exc,C03Error) else "unexpected_response"
        if output.get("gateway_probe"):
            output["status"]="BLOCKED"
    except (ValueError, KeyError, C03Error) as exc:
        output.update(status="FAIL",reason=exc.message if isinstance(exc,C03Error) else "invalid_sandbox_configuration")
    print(json.dumps(output))
    return 0 if output["status"]=="PASS" else 1
