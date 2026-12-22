"""Standalone concurrent webhook / payment-confirmation check (local mock provider).

Run (from repository root):
  docker compose -f poc/team-c-backend/experiments/C03/docker-compose.yml --profile test \\
    run --rm tests python /app/scripts/concurrency_webhook.py

Prints one JSON line per scenario + a final invariant line. Exit code 1 on any violation.
"""

from __future__ import annotations

import sys
import uuid

from _common import emit, global_invariants, now, rows, run_parallel, scalar, seed_org, uid

from c03 import db, payments
from c03.errors import CallbackRejected
from c03.providers import build_mock_callback


def pending_payment(org_id: str, key: str = "buy") -> dict:
    ctx = seed_org(org_id)
    out = payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key=f"{key}-{org_id}", now=now())
    out["owner"] = ctx["owner"]
    return out


def payload_for(payment_id: str, event_id: str, txn_ref: str) -> dict:
    payment = rows("SELECT * FROM payments WHERE id=%s", (payment_id,))[0]
    t = now()
    return build_mock_callback(payment, event_id=event_id, txn_ref=txn_ref, paid_at=t, event_time=t)


def check(ok: bool, message: str) -> bool:
    if not ok:
        emit("ASSERTION_FAILED", {"message": message})
    return ok


def main() -> int:
    db.migrate()
    all_ok = True

    # 1) same signed callback delivered concurrently 8 times -> one applied, seven duplicate no-ops
    org = uid("w_dup")
    out = pending_payment(org)
    payload = payload_for(out["id"], "evt-race-1", "TXN-RACE-1")
    results, elapsed = run_parallel(lambda i: payments.handle_provider_callback("mock", payload, now=now()), 8)
    ok = [r for r in results if r["ok"]]
    outcomes = [r["result"]["outcome"] for r in ok]
    active_subs = scalar("SELECT COUNT(*) FROM subscriptions WHERE org_id=%s AND status='active'", (org,))
    revenue = scalar("SELECT COUNT(*) FROM revenue_entries WHERE org_id=%s AND kind='confirmed'", (org,))
    confirmations = scalar("SELECT COUNT(*) FROM payment_confirmations WHERE payment_id=%s", (out["id"],))
    events = scalar("SELECT COUNT(*) FROM provider_events WHERE provider_event_id='evt-race-1'")
    good = check(len(ok) == 8, "some deliveries errored") & check(outcomes.count("applied") == 1, "applied != 1") \
        & check(outcomes.count("duplicate") == 7, "duplicates != 7") & check(active_subs == 1, "active subs != 1") \
        & check(revenue == 1, "revenue rows != 1") & check(confirmations == 1, "confirmations != 1") & check(events == 1, "event rows != 1")
    emit("webhook_same_event", {"threads": 8, "outcomes": {"applied": outcomes.count("applied"),
         "duplicate": outcomes.count("duplicate")}, "elapsed_seconds": round(elapsed, 4),
         "sql_final": {"active_subscriptions": active_subs, "confirmed_revenue_rows": revenue,
                       "payment_confirmations": confirmations, "provider_event_rows": events}, "pass": bool(good)})
    all_ok &= bool(good)

    # 2) eight distinct signed events (distinct event ids + txn refs) for the same payment -> one confirmation
    org = uid("w_multi")
    out = pending_payment(org)
    payloads = [payload_for(out["id"], f"evt-multi-{i}", f"TXN-MULTI-{i}") for i in range(8)]
    results, elapsed = run_parallel(lambda i: payments.handle_provider_callback("mock", payloads[i], now=now()), 8)
    applied = [r for r in results if r["ok"] and r["result"]["outcome"] == "applied"]
    rejected = [r for r in results if not r["ok"]]
    reasons = sorted({r.get("reason") for r in rejected})
    active_subs = scalar("SELECT COUNT(*) FROM subscriptions WHERE org_id=%s AND status='active'", (org,))
    revenue = scalar("SELECT COUNT(*) FROM revenue_entries WHERE org_id=%s AND kind='confirmed'", (org,))
    confirmations = scalar("SELECT COUNT(*) FROM payment_confirmations WHERE payment_id=%s", (out["id"],))
    good = check(len(applied) == 1, "applied != 1") & check(len(rejected) == 7, "rejected != 7") \
        & check(all(r["error"] == "CallbackRejected" for r in rejected), "unexpected error type") \
        & check(set(reasons) <= {"duplicate_payment", "txn_ref_conflict"}, f"unexpected reasons {reasons}") \
        & check(active_subs == 1 and revenue == 1 and confirmations == 1, "counts != 1")
    emit("webhook_distinct_events_same_payment", {"threads": 8, "applied": len(applied), "rejected": len(rejected),
         "reject_reasons": reasons, "elapsed_seconds": round(elapsed, 4),
         "sql_final": {"active_subscriptions": active_subs, "confirmed_revenue_rows": revenue,
                       "payment_confirmations": confirmations}, "pass": bool(good)})
    all_ok &= bool(good)

    # 3) two DIFFERENT pending payments pointing at the same pending subscription -> activation happens once
    org = uid("w_dual")
    first = pending_payment(org)
    second_id = str(uuid.uuid4())
    order_ref = f"MOCK-ORD-{uuid.uuid4().hex[:20].upper()}"

    def insert_second(cur):
        cur.execute(
            "INSERT INTO payments (id, org_id, subscription_id, purpose, plan_code, billing_periods, amount_minor, currency, "
            "description, status, provider, provider_order_ref, idempotency_key, created_by, expires_at, created_at, updated_at) "
            "VALUES (%s,%s,%s,'purchase','base_standard',1,199000,'VND','synthetic dual','pending','mock',%s,'dual-2',%s,"
            "now() + interval '15 minutes', now(), now())",
            (second_id, org, first["subscription_id"], order_ref, first["owner"]),
        )
    db.run_tx(insert_second)
    p1 = payload_for(first["id"], "evt-dual-1", "TXN-DUAL-1")
    p2 = payload_for(second_id, "evt-dual-2", "TXN-DUAL-2")
    payloads = [p1, p2]
    results, elapsed = run_parallel(lambda i: payments.handle_provider_callback("mock", payloads[i], now=now()), 2)
    applied = [r for r in results if r["ok"]]
    rejected = [r for r in results if not r["ok"]]
    active_subs = scalar("SELECT COUNT(*) FROM subscriptions WHERE org_id=%s AND status='active'", (org,))
    revenue = scalar("SELECT COUNT(*) FROM revenue_entries WHERE org_id=%s AND kind='confirmed'", (org,))
    confirmations = scalar("SELECT COUNT(*) FROM payment_confirmations WHERE payment_id IN (%s,%s)", (first["id"], second_id))
    pending_left = scalar("SELECT COUNT(*) FROM payments WHERE org_id=%s AND status='pending'", (org,))
    good = check(len(applied) == 1 and len(rejected) == 1, "expected exactly one winner") \
        & check(active_subs == 1, "active subs != 1") & check(revenue == 1, "revenue != 1") \
        & check(confirmations == 1, "confirmations != 1") & check(pending_left == 1, "loser payment should stay pending")
    emit("webhook_dual_payment_single_activation", {"threads": 2, "applied": len(applied), "rejected": len(rejected),
         "reject_reasons": sorted({r.get("reason") for r in rejected}), "elapsed_seconds": round(elapsed, 4),
         "sql_final": {"active_subscriptions": active_subs, "confirmed_revenue_rows": revenue,
                       "payment_confirmations": confirmations, "still_pending_payments": pending_left}, "pass": bool(good)})
    all_ok &= bool(good)

    # 4) concurrent checkouts with the SAME idempotency key -> one payment row, all callers get it
    org = uid("w_ck_same")
    ctx = seed_org(org)
    results, elapsed = run_parallel(
        lambda i: payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="same-key", now=now()), 8
    )
    ok = [r for r in results if r["ok"]]
    ids = {r["result"]["id"] for r in ok}
    payments_rows = scalar("SELECT COUNT(*) FROM payments WHERE org_id=%s", (org,))
    subs_rows = scalar("SELECT COUNT(*) FROM subscriptions WHERE org_id=%s", (org,))
    good = check(len(ok) == 8, f"checkout errors: {[r for r in results if not r['ok']][:2]}") & check(len(ids) == 1, "payment ids differ") \
        & check(payments_rows == 1 and subs_rows == 1, "duplicate rows")
    emit("checkout_same_idempotency_key", {"threads": 8, "succeeded": len(ok), "distinct_payment_ids": len(ids),
         "elapsed_seconds": round(elapsed, 4), "sql_final": {"payment_rows": payments_rows, "subscription_rows": subs_rows},
         "pass": bool(good)})
    all_ok &= bool(good)

    # 5) concurrent checkouts with DISTINCT keys -> exactly one pending payment/subscription
    org = uid("w_ck_diff")
    ctx = seed_org(org)
    results, elapsed = run_parallel(
        lambda i: payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key=f"key-{i}", now=now()), 8
    )
    ok = [r for r in results if r["ok"]]
    codes = sorted({r.get("code") for r in results if not r["ok"]})
    payments_rows = scalar("SELECT COUNT(*) FROM payments WHERE org_id=%s", (org,))
    subs_rows = scalar("SELECT COUNT(*) FROM subscriptions WHERE org_id=%s AND status='pending_payment'", (org,))
    good = check(len(ok) == 1, "more than one checkout succeeded") & check(payments_rows == 1 and subs_rows == 1, "duplicate rows") \
        & check(set(codes) <= {"checkout_in_progress", "already_subscribed"}, f"unexpected codes {codes}")
    emit("checkout_distinct_keys", {"threads": 8, "succeeded": len(ok), "failure_codes": codes,
         "elapsed_seconds": round(elapsed, 4), "sql_final": {"payment_rows": payments_rows,
         "pending_subscription_rows": subs_rows}, "pass": bool(good)})
    all_ok &= bool(good)

    inv = global_invariants()
    emit("sql_invariants", {"pass": inv["ok"], "violations": inv["violations"], "checks": inv["checks"]})
    all_ok &= inv["ok"]
    emit("summary", {"pass": bool(all_ok)})
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
