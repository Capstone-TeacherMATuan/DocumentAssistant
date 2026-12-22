"""Standalone concurrent quota check (seats, storage, AI, idempotency, cross-tenant).

Run (from repository root):
  docker compose -f poc/team-c-backend/experiments/C03/docker-compose.yml --profile test \\
    run --rm tests python /app/scripts/concurrency_quota.py

Prints one JSON line per scenario + a final invariant line. Exit code 1 on any violation.
"""

from __future__ import annotations

import sys

from _common import emit, global_invariants, now, rows, run_parallel, scalar, seed_org, uid

from c03 import db, entitlements, payments


def activate(org_id: str, plan_code: str) -> dict:
    ctx = seed_org(org_id)
    checkout = payments.create_checkout(ctx["owner"], plan_code, "purchase", idempotency_key=f"buy-{org_id}", now=now())
    payload = _signed_success(checkout["id"], f"evt-{org_id}", f"TXN-{org_id}")
    payments.handle_provider_callback("mock", payload, now=now())
    ctx["payment_id"] = checkout["id"]
    return ctx


def _signed_success(payment_id: str, event_id: str, txn_ref: str) -> dict:
    from c03.providers import build_mock_callback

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
    t = now()

    # 1) seats: base_standard seat_limit=3, 12 contenders
    org = uid("q_seats")
    ctx = activate(org, "base_standard")
    n = 12
    results, elapsed = run_parallel(lambda i: entitlements.add_member(ctx["owner"], f"emp-{i}", now=t), n)
    ok = [r for r in results if r["ok"]]
    ent = rows("SELECT seats_used, seat_limit FROM org_entitlements WHERE org_id=%s", (org,))[0]
    active_rows = scalar("SELECT COUNT(*) FROM seat_members WHERE org_id=%s AND status='active'", (org,))
    codes = sorted({r.get("code") for r in results if not r["ok"]})
    good = check(len(ok) == 3, "seat successes != 3") & check(ent["seats_used"] == 3 == ent["seat_limit"], "seat counter != limit") \
        & check(active_rows == 3, "active seat rows != 3") & check(codes == ["seat_limit_exceeded"], "unexpected failure codes")
    emit("seats", {"threads": n, "limit": 3, "succeeded": len(ok), "rejected": len(results) - len(ok),
                   "failure_codes": codes, "elapsed_seconds": round(elapsed, 4), "sql_final": {"seats_used": ent["seats_used"],
                   "seat_limit": ent["seat_limit"], "active_seat_rows": active_rows}, "pass": bool(good)})
    all_ok &= bool(good)

    # 2) storage: 12 uploads of 100 bytes against a 1000-byte limit -> 10 succeed
    org = uid("q_storage")
    ctx = activate(org, "base_standard")
    entitlements.admin_set_limits(ctx["owner"], storage_limit_bytes=1000, now=t)
    results, elapsed = run_parallel(lambda i: entitlements.upload_object(ctx["owner"], f"obj-{i}.bin", 100, now=t), 12)
    ok = [r for r in results if r["ok"]]
    ent = rows("SELECT storage_used_bytes, storage_limit_bytes FROM org_entitlements WHERE org_id=%s", (org,))[0]
    obj_rows = scalar("SELECT COUNT(*) FROM storage_objects WHERE org_id=%s AND status='active'", (org,))
    codes = sorted({r.get("code") for r in results if not r["ok"]})
    good = check(len(ok) == 10, "storage successes != 10") & check(ent["storage_used_bytes"] == 1000, "storage counter != 1000") \
        & check(obj_rows == 10, "object rows != 10") & check(codes == ["storage_limit_exceeded"], "unexpected failure codes")
    emit("storage", {"threads": 12, "size_bytes": 100, "limit_bytes": 1000, "succeeded": len(ok), "rejected": len(results) - len(ok),
                     "failure_codes": codes, "elapsed_seconds": round(elapsed, 4), "sql_final": {
                         "storage_used_bytes": ent["storage_used_bytes"], "storage_limit_bytes": ent["storage_limit_bytes"],
                         "active_object_rows": obj_rows}, "pass": bool(good)})
    all_ok &= bool(good)

    # 3) AI: base_standard summarize limit 20, 30 contenders asking 1 unit each -> 20 succeed
    org = uid("q_ai")
    ctx = activate(org, "base_standard")
    results, elapsed = run_parallel(
        lambda i: entitlements.consume_ai(ctx["owner"], "summarize", units=1, idempotency_key=f"ai-{i}", now=t), 30
    )
    ok = [r for r in results if r["ok"]]
    win = rows("SELECT used_units, limit_units FROM ai_usage_windows WHERE org_id=%s AND feature='summarize'", (org,))[0]
    charges = scalar("SELECT COALESCE(SUM(units),0) FROM ai_usage_charges WHERE org_id=%s", (org,))
    codes = sorted({r.get("code") for r in results if not r["ok"]})
    good = check(len(ok) == 20, "AI successes != 20") & check(win["used_units"] == 20 == win["limit_units"], "AI window != limit") \
        & check(charges == 20, "charge ledger sum != 20") & check(codes == ["ai_limit_exceeded"], "unexpected failure codes")
    emit("ai", {"threads": 30, "limit": 20, "succeeded": len(ok), "rejected": len(results) - len(ok), "failure_codes": codes,
                "elapsed_seconds": round(elapsed, 4), "sql_final": {"used_units": win["used_units"],
                "limit_units": win["limit_units"], "charge_ledger_units": charges}, "pass": bool(good)})
    all_ok &= bool(good)

    # 4) AI same-operation replay: 8 threads, same idempotency key, 3 units -> deducted once
    org = uid("q_ai_idem")
    ctx = activate(org, "base_standard")
    results, elapsed = run_parallel(
        lambda i: entitlements.consume_ai(ctx["owner"], "summarize", units=3, idempotency_key="same-op", now=t), 8
    )
    ok = [r for r in results if r["ok"]]
    win = rows("SELECT used_units FROM ai_usage_windows WHERE org_id=%s AND feature='summarize'", (org,))[0]
    charge_rows = scalar("SELECT COUNT(*) FROM ai_usage_charges WHERE org_id=%s AND idempotency_key='same-op'", (org,))
    charge_ids = {r["result"]["charge_id"] for r in ok}
    replayed_false = sum(1 for r in ok if r["result"]["replayed"] is False)
    good = check(len(ok) == 8, "not all replays succeeded") & check(win["used_units"] == 3, "used != 3") \
        & check(charge_rows == 1, "charge rows != 1") & check(len(charge_ids) == 1, "multiple charge ids") \
        & check(replayed_false == 1, "expected exactly one non-replayed")
    emit("ai_idempotent_replay", {"threads": 8, "units": 3, "succeeded": len(ok), "distinct_charge_ids": len(charge_ids),
                                  "non_replayed": replayed_false, "elapsed_seconds": round(elapsed, 4),
                                  "sql_final": {"used_units": win["used_units"], "charge_rows": charge_rows}, "pass": bool(good)})
    all_ok &= bool(good)

    # 5) cross-tenant: org A (limit 3) and org B (limit 5) contend simultaneously
    org_a, org_b = uid("q_tenant_a"), uid("q_tenant_b")
    a = activate(org_a, "base_standard")
    b = activate(org_b, "base_plus")
    entitlements.admin_set_limits(b["owner"], seat_limit=5, now=t)
    barrier_results = {}

    def tenant_worker(i):
        ctx = a if i % 2 == 0 else b
        return entitlements.add_member(ctx["owner"], f"emp-{i}", now=t)

    # dedicated barrier across both tenants
    import threading
    from concurrent.futures import ThreadPoolExecutor
    import time as _time
    barrier = threading.Barrier(12)
    started = _time.perf_counter()

    def worker(i):
        barrier.wait(timeout=30)
        try:
            return {"index": i, "ok": True, "result": tenant_worker(i)}
        except Exception as exc:  # noqa: BLE001
            return {"index": i, "ok": False, "code": getattr(exc, "code", None)}
    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(worker, range(12)))
    elapsed = _time.perf_counter() - started
    a_used = rows("SELECT seats_used, seat_limit FROM org_entitlements WHERE org_id=%s", (org_a,))[0]
    b_used = rows("SELECT seats_used, seat_limit FROM org_entitlements WHERE org_id=%s", (org_b,))[0]
    a_members = [r["member_id"] for r in rows("SELECT member_id FROM seat_members WHERE org_id=%s AND status='active'", (org_a,))]
    b_members = [r["member_id"] for r in rows("SELECT member_id FROM seat_members WHERE org_id=%s AND status='active'", (org_b,))]
    good = check(a_used["seats_used"] == 3 and b_used["seats_used"] == 5, "tenant counters wrong") \
        & check(len(a_members) == 3 and len(b_members) == 5, "tenant member rows wrong") \
        & check(all(int(m.split("-")[1]) % 2 == 0 for m in a_members), "org A consumed org B's request") \
        & check(all(int(m.split("-")[1]) % 2 == 1 for m in b_members), "org B consumed org A's request")
    emit("cross_tenant_seats", {"threads": 12, "org_a_limit": 3, "org_b_limit": 5, "org_a_used": a_used["seats_used"],
                                "org_b_used": b_used["seats_used"], "elapsed_seconds": round(elapsed, 4),
                                "sql_final": {"org_a_members": len(a_members), "org_b_members": len(b_members)},
                                "pass": bool(good)})
    all_ok &= bool(good)

    inv = global_invariants()
    emit("sql_invariants", {"pass": inv["ok"], "violations": inv["violations"], "checks": inv["checks"]})
    all_ok &= inv["ok"]
    emit("summary", {"pass": bool(all_ok)})
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
