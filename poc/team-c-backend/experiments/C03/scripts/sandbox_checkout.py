"""Provision three synthetic C03 tenants and produce private sandbox checkout links."""
import argparse
import html
import json
from pathlib import Path
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import uuid

ROOT=Path(__file__).resolve().parents[4]
EXPERIMENT=Path(__file__).resolve().parents[1]
API="http://127.0.0.1:18083"
PROVIDERS=("vnpay","momo","zalopay")


def call(path,actor,body):
    request=Request(API+path,data=json.dumps(body).encode(),headers={
        "X-Actor-Id":actor,"Content-Type":"application/json"})
    with urlopen(request,timeout=35) as response:
        return json.load(response)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--provider",choices=PROVIDERS)
    parser.add_argument("--private-dir",type=Path,default=Path(tempfile.gettempdir())/"c03-sandbox")
    args=parser.parse_args()
    target=args.private_dir.resolve()
    if target.is_relative_to(ROOT):
        parser.error("write the checkout links outside the repository")
    target.mkdir(parents=True,exist_ok=True)
    providers=(args.provider,) if args.provider else PROVIDERS
    run=uuid.uuid4().hex[:10]
    actors={name:f"sandbox_{run}_{name}" for name in providers}
    seed="""import sys
from c03 import db
def op(cur):
    for actor in sys.argv[1:]:
        cur.execute("INSERT INTO app_orgs(id,name) VALUES(%s,%s)", (actor,"Synthetic sandbox"))
        cur.execute("INSERT INTO app_actors(id,org_id,role,is_org_admin,display_name) VALUES(%s,%s,'owner',true,%s)",
                    (actor,actor,"Sandbox owner"))
db.run_tx(op)
"""
    compose=["docker","compose","-p","c03-sandbox","--env-file",str(EXPERIMENT/".env"),"-f",
             str(EXPERIMENT/"docker-compose.yml"),"-f",str(EXPERIMENT/"compose.sandbox.yml")]
    subprocess.run([*compose,"exec","-T","api","python","-c",seed,*actors.values()],check=True)
    rows=[]
    links=[]
    for provider, actor in actors.items():
        started=time.monotonic()
        row={"provider":provider,"result":"FAIL"}
        try:
            checkout=call("/checkout",actor,{"plan_code":"base_standard","provider":provider,
                                            "idempotency_key":str(uuid.uuid4())})
            url=checkout["checkout_url"]
            row.update(result="PASS",host=urlsplit(url).hostname,checkout_ms=round((time.monotonic()-started)*1000,1))
            links.append(f'<li><a rel="noreferrer" href="{html.escape(url,quote=True)}">{provider}</a> '
                         f'· {html.escape(checkout["expires_at"])}</li>')
            try:
                result=call(f"/payments/{checkout['id']}/reconcile",actor,{})
                row["query_provider_status"]=result["provider_status"]
            except HTTPError as exc:
                reply=json.loads(exc.read())
                row["query_error"]=reply.get("error",{}).get("code","http_error")
            row["payment_id"]=checkout["id"]
        except HTTPError as exc:
            reply=json.loads(exc.read())
            failure=reply.get("error",{})
            row.update(http=exc.code,reason=failure.get("message","provider checkout failed"))
        except (URLError,ValueError,KeyError):
            row["reason"]="local_or_provider_response_error"
        rows.append(row)
    output=target/"checkout.html"
    output.write_text('<meta charset="utf-8"><meta name="referrer" content="no-referrer">'
                      '<title>C03 sandbox checkout</title><h1>C03 sandbox</h1>'
                      '<p>Use only provider-provided sandbox cards or test accounts.</p><ul>'
                      +"".join(links)+"</ul>",encoding="utf-8")
    (target/"orders.json").write_text(json.dumps({"actors":actors,"orders":rows},indent=2),encoding="utf-8")
    print(json.dumps({"orders":rows,"private_checkout_file":str(output)},indent=2))
    return 0 if all(row["result"]=="PASS" for row in rows) else 1


if __name__=="__main__":
    raise SystemExit(main())
