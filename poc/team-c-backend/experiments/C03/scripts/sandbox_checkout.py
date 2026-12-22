"""Create an on-demand C03 Sandbox checkout or reconcile an existing order."""

import argparse
from datetime import datetime, timedelta, timezone
import html
import json
from pathlib import Path
import subprocess
import tempfile
import uuid
import webbrowser


ROOT = Path(__file__).resolve().parents[5]
EXPERIMENT = Path(__file__).resolve().parents[1]
API = "http://127.0.0.1:18083"
VIETNAM = timezone(timedelta(hours=7))
METHODS = {
    "vnpay": {"atm": None, "gateway": None},
    "momo": {"atm": "payWithATM", "credit": "payWithCC", "wallet": "captureWallet", "choose": "payWithMethod"},
    "zalopay": {"atm": "domestic_card", "gateway": None},
}
DEFAULT_METHOD = {"vnpay": "gateway", "momo": "atm", "zalopay": "atm"}
CASES = {"vnpay": {"success", "failure", "cancel"}, "zalopay": {"success", "failure"}}

CREATE = """
import json, os, sys, uuid
from c03 import db, payments
from c03.errors import C03Error

provider, method, amount, case = sys.argv[1:]
if os.environ.get("PAYMENT_ENV") != "sandbox":
    raise SystemExit("The c03-sandbox API must run with PAYMENT_ENV=sandbox")

actor = f"sandbox_{uuid.uuid4().hex}_{provider}"

def seed(cur):
    cur.execute("INSERT INTO app_orgs(id,name) VALUES(%s,%s)", (actor, "C03 sandbox checkout"))
    cur.execute(
        "INSERT INTO app_actors(id,org_id,role,is_org_admin,display_name) VALUES(%s,%s,'owner',true,%s)",
        (actor, actor, "Sandbox owner"),
    )

db.run_tx(seed)
try:
    order = payments.create_checkout(
        actor, "base_standard", provider_name=provider,
        idempotency_key=uuid.uuid4().hex, _sandbox_amount=int(amount),
    )
except C03Error as exc:
    print(json.dumps({"provider": provider, "result": "FAIL", "error": exc.code, "message": str(exc)}))
    raise SystemExit(0)

print(json.dumps({
    "provider": provider, "method": method, "case": case or None, "result": "PASS", "actor": actor,
    "payment_id": order["id"], "provider_order_ref": order["provider_order_ref"],
    "momo_request_id": order["provider_order_ref"] if provider == "momo" else None,
    "amount_vnd": order["amount_minor"], "checkout_url": order["checkout_url"],
    "expires_at": order["expires_at"],
}, default=str))
"""

STATUS = """
from datetime import datetime, timezone
from hashlib import sha256
import json, os, sys, uuid
from urllib.parse import urlencode
from c03 import db, mailbox_client, payments
from c03.errors import C03Error

if os.environ.get("PAYMENT_ENV") != "sandbox":
    raise SystemExit("The c03-sandbox API must run with PAYMENT_ENV=sandbox")
payment_id = uuid.UUID(sys.argv[1])
query_digest = sha256((str(payment_id)+":query").encode()).hexdigest()

def read(cur):
    cur.execute('''
        SELECT p.id,p.created_by,p.provider,p.provider_order_ref,p.status,p.amount_minor,p.currency,
               p.expires_at,p.confirmed_at,c.provider_txn_ref,c.signature_verified,
               s.id AS subscription_id,s.status AS subscription_status,
               s.activated_by_payment_id=p.id AS subscription_activated_by_order,
               (SELECT count(*) FROM revenue_entries r
                WHERE r.payment_id=p.id AND r.kind='confirmed') AS revenue_count,
               (SELECT coalesce(sum(r.amount_minor),0) FROM revenue_entries r
                WHERE r.payment_id=p.id AND r.kind='confirmed') AS revenue_vnd,
               (SELECT json_agg(json_build_object(
                   'outcome',e.outcome,'reject_reason',e.reject_reason,'signature_valid',e.signature_valid,
                   'received_at',e.received_at,'source',
                   CASE WHEN e.payload_digest=%s THEN 'provider_query' ELSE 'provider_callback' END)
                   ORDER BY e.received_at)
                FROM provider_events e WHERE e.payment_id=p.id) AS processed_events
        FROM payments p LEFT JOIN subscriptions s ON s.id=p.subscription_id
        LEFT JOIN payment_confirmations c ON c.payment_id=p.id
        WHERE p.id=%s AND p.provider<>'mock'
    ''', (query_digest, payment_id))
    return cur.fetchone()

order = db.run_tx(read)
if not order:
    raise SystemExit("Sandbox order not found in c03-sandbox")
try:
    reconciliation = payments.reconcile_sandbox(order["created_by"], str(payment_id))
except C03Error as exc:
    reconciliation = {"error": exc.code, "message": str(exc), "reason": getattr(exc, "reason", None)}

latest = dict(db.run_tx(read))
latest.pop("created_by")
latest["reconciliation"] = reconciliation
try:
    events = mailbox_client.call("/api/v1/events?"+urlencode({"internal_order": str(payment_id)}))
    for event in events:
        for name in ("ingested", "acked"):
            if event[name] is not None:
                event[name] = datetime.fromtimestamp(event[name], timezone.utc).isoformat()
    latest["mailbox_events"] = events
except C03Error as exc:
    latest["mailbox_error"] = exc.code
print(json.dumps(latest, default=str))
"""


def container_json(program, *args, overrides=None):
    command = [
        "docker", "compose", "-p", "c03-sandbox", "--env-file", str(EXPERIMENT / ".env"),
        "-f", str(EXPERIMENT / "docker-compose.yml"), "-f", str(EXPERIMENT / "compose.sandbox.yml"),
        "exec", "-T",
    ]
    for key, value in (overrides or {}).items():
        command.extend(("-e", f"{key}={value}"))
    result = subprocess.run(
        [*command, "api", "python", "-", *map(str, args)],
        input=program, encoding="utf-8", stdout=subprocess.PIPE,
    )
    if result.returncode != 0:
        raise SystemExit(result.returncode)
    return json.loads(result.stdout)


def service_overrides(provider, method):
    value = METHODS[provider][method]
    if provider == "momo":
        return {"MOMO_REQUEST_TYPE": value}
    if provider == "zalopay":
        return {"ZALOPAY_PREFERRED_PAYMENT_METHOD": value or ""}
    return {}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=tuple(METHODS))
    parser.add_argument("--method", choices=sorted({method for methods in METHODS.values() for method in methods}))
    parser.add_argument("--amount", type=int, help="Sandbox amount in VND. Default: 199000.")
    parser.add_argument("--case", choices=("success", "failure", "cancel"), help="Label a VNPay or ZaloPay test run.")
    parser.add_argument("--status", type=uuid.UUID, metavar="PAYMENT_ID", help="Reconcile and inspect an existing Sandbox order.")
    parser.add_argument("--no-browser", action="store_true", help="Print the URL without opening a browser.")
    parser.add_argument("--private-dir", type=Path, default=Path(tempfile.gettempdir()) / "c03-sandbox")
    args = parser.parse_args()

    target = args.private_dir.resolve()
    if target.is_relative_to(ROOT):
        parser.error("store checkout links and status reports outside the repository")
    if args.status and (args.provider or args.method or args.amount is not None or args.case or args.no_browser):
        parser.error("--status cannot be combined with checkout options")
    if args.method and (not args.provider or args.method not in METHODS[args.provider]):
        parser.error("choose a method supported by --provider")
    if args.case and args.case not in CASES.get(args.provider, set()):
        parser.error("choose a case supported by --provider")
    amount = 199000 if args.amount is None else args.amount
    if not 1 <= amount <= 100_000_000:
        parser.error("--amount must be between 1 and 100000000 VND")
    target.mkdir(parents=True, exist_ok=True)

    if args.status:
        report = container_json(STATUS, args.status)
        case_file = target / f"case-{args.status}.json"
        if case_file.exists():
            report["test_case"] = json.loads(case_file.read_text(encoding="utf-8"))
        status = report["status"]
        provider_status = report["reconciliation"].get("provider_status")
        if status in {"confirmed", "partially_refunded", "refunded"}:
            stage = "success"
        elif status in {"failed", "expired"} or provider_status == "attempt_failed":
            stage = "failure"
        else:
            stage = "pending"
        report["result_page"] = f"{API}/sandbox/result/{stage}"
        evidence = target / f"status-{args.status}.json"
        evidence.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        print(f"Evidence: {evidence}")
        return 0 if "error" not in report["reconciliation"] and "mailbox_error" not in report else 1

    providers = (args.provider,) if args.provider else METHODS
    rows, links, actors = [], [], {}
    for provider in providers:
        method = args.method or DEFAULT_METHOD[provider]
        row = container_json(CREATE, provider, method, amount, args.case or "",
                             overrides=service_overrides(provider, method))
        if row["result"] == "PASS":
            row["expires_at_vn"] = datetime.fromisoformat(row["expires_at"]).astimezone(VIETNAM).isoformat()
            actors[provider] = row.pop("actor")
            if provider == "vnpay" and method == "atm":
                row["gateway_step"] = "Select domestic ATM / bank account, then select NCB."
            if row["case"]:
                case_file = target / f'case-{row["payment_id"]}.json'
                case_file.write_text(json.dumps({"method": method, "case": row["case"]}), encoding="utf-8")
            url = html.escape(row["checkout_url"], quote=True)
            links.append(f'<li><a rel="noreferrer" href="{url}">{provider} ({method})</a> '
                         f'· {row["expires_at_vn"]}</li>')
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False, indent=2))

    if links:
        output = target / "checkout.html"
        output.write_text(
            '<meta charset="utf-8"><meta name="referrer" content="no-referrer">'
            '<title>C03 Sandbox</title><h1>C03 Sandbox</h1><ul>' + "".join(links) + "</ul>",
            encoding="utf-8",
        )
        manifest = {"actors": actors, "orders": [{k: v for k, v in row.items() if k != "checkout_url"} for row in rows]}
        (target / "orders.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        if not args.no_browser:
            webbrowser.open(rows[0]["checkout_url"] if len(rows) == 1 else output.as_uri(), new=2)
    return 0 if all(row["result"] == "PASS" for row in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
