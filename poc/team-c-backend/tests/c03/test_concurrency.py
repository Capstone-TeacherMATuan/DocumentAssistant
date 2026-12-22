"""Real parallel contention tests using separate PostgreSQL connections.

Each worker thread runs a service call (its own connection/transaction) behind a
threading.Barrier so the requests genuinely contend on the same rows.
Run output includes elapsed wall time; SQL invariants are asserted afterwards.
"""

import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest

from c03 import db, debts, entitlements, payments
from c03.errors import CallbackRejected, InvalidStateError, LimitExceededError
from helpers import NOW, active_org, callback_for, count, deliver, ent_row, new_org, rows, scalar


def run_parallel(fn, n: int):
    barrier = threading.Barrier(n)
    started = time.perf_counter()

    def worker(i):
        barrier.wait(timeout=30)
        try:
            return ("ok", fn(i))
        except Exception as exc:  # noqa: BLE001 - collected for assertions
            return ("err", exc)

    with ThreadPoolExecutor(max_workers=n) as pool:
        results = list(pool.map(worker, range(n)))
    elapsed = time.perf_counter() - started
    return results, elapsed


def global_invariants() -> dict:
    checks = {
        "orgs_with_multiple_active_subscriptions": scalar(
            "SELECT COUNT(*) FROM (SELECT org_id FROM subscriptions WHERE status='active' GROUP BY org_id HAVING COUNT(*) > 1) x"
        ),
        "orgs_with_multiple_pending_subscriptions": scalar(
            "SELECT COUNT(*) FROM (SELECT org_id FROM subscriptions WHERE status='pending_payment' GROUP BY org_id HAVING COUNT(*) > 1) x"
        ),
        "seat_counter_mismatch": scalar(
            "SELECT COUNT(*) FROM org_entitlements e WHERE e.seats_used <> "
            "(SELECT COUNT(*) FROM seat_members m WHERE m.org_id=e.org_id AND m.status='active')"
        ),
        "storage_counter_mismatch": scalar(
            "SELECT COUNT(*) FROM org_entitlements e WHERE e.storage_used_bytes <> "
            "(SELECT COALESCE(SUM(o.size_bytes),0) FROM storage_objects o WHERE o.org_id=e.org_id AND o.status='active')"
        ),
        "seat_over_limit": scalar("SELECT COUNT(*) FROM org_entitlements WHERE seats_used > seat_limit"),
        "storage_over_limit": scalar("SELECT COUNT(*) FROM org_entitlements WHERE storage_used_bytes > storage_limit_bytes"),
        "ai_window_mismatch": scalar(
            "SELECT COUNT(*) FROM ai_usage_windows w WHERE w.used_units <> "
            "(SELECT COALESCE(SUM(c.units),0) FROM ai_usage_charges c WHERE c.window_id=w.id)"
        ),
        "ai_windows_over_limit": scalar("SELECT COUNT(*) FROM ai_usage_windows WHERE used_units > limit_units"),
        "confirmed_payments_without_confirmation": scalar(
            "SELECT COUNT(*) FROM payments p WHERE p.status IN ('confirmed','partially_refunded','refunded') "
            "AND NOT EXISTS (SELECT 1 FROM payment_confirmations c WHERE c.payment_id=p.id)"
        ),
        "confirmed_payments_without_revenue": scalar(
            "SELECT COUNT(*) FROM payments p WHERE p.status IN ('confirmed','partially_refunded','refunded') "
            "AND (SELECT COUNT(*) FROM revenue_entries r WHERE r.payment_id=p.id AND r.kind='confirmed') <> 1"
        ),
        "confirmed_revenue_without_confirmed_payment": scalar(
            "SELECT COUNT(*) FROM revenue_entries r JOIN payments p ON p.id=r.payment_id WHERE r.kind='confirmed' "
            "AND p.status NOT IN ('confirmed','partially_refunded','refunded')"
        ),
        "duplicate_confirmed_revenue_rows": scalar(
            "SELECT COUNT(*) FROM (SELECT payment_id FROM revenue_entries WHERE kind='confirmed' GROUP BY payment_id HAVING COUNT(*) > 1) x"
        ),
        "purchase_payments_activated_more_than_once": scalar(
            "SELECT COUNT(*) FROM (SELECT activated_by_payment_id FROM subscriptions WHERE activated_by_payment_id IS NOT NULL "
            "GROUP BY activated_by_payment_id HAVING COUNT(*) > 1) x"
        ),
        "active_subscriptions_without_matching_entitlement": scalar(
            "SELECT COUNT(*) FROM subscriptions s JOIN org_entitlements e ON e.org_id=s.org_id "
            "WHERE s.status='active' AND e.subscription_id <> s.id"
        ),
        "duplicate_applied_provider_events": scalar(
            "SELECT COUNT(*) FROM (SELECT provider, provider_event_id FROM provider_events WHERE outcome='applied' "
            "GROUP BY provider, provider_event_id HAVING COUNT(*) > 1) x"
        ),
    }
    bad = {k: v for k, v in checks.items() if v != 0}
    assert not bad, f"invariant violations: {bad}"
    return checks


def test_concurrent_seat_additions_never_overflow(record_property):
    ctx = active_org("org_a", "base_standard")  # seat_limit 3
    n = 12
    results, elapsed = run_parallel(lambda i: entitlements.add_member(ctx["owner"], f"emp-{i}", now=NOW), n)
    ok = [r for s, r in results if s == "ok"]
    errs = [r for s, r in results if s == "err"]
    assert len(ok) == 3, f"expected exactly 3 seats granted, got {len(ok)}"
    assert len(errs) == n - 3
    assert all(isinstance(e, LimitExceededError) and e.code == "seat_limit_exceeded" for e in errs), errs
    ent = ent_row("org_a")
    assert ent["seats_used"] == 3 == ent["seat_limit"]
    assert count("seat_members", "org_id='org_a' AND status='active'") == 3
    assert count("seat_members", "org_id='org_a'") == 3
    global_invariants()
    record_property("elapsed_seconds", round(elapsed, 4))


def test_concurrent_storage_uploads_never_overflow(record_property):
    ctx = active_org("org_a", "base_standard")
    entitlements.admin_set_limits(ctx["owner"], storage_limit_bytes=1000, now=NOW)
    n = 12
    results, elapsed = run_parallel(
        lambda i: entitlements.upload_object(ctx["owner"], f"docs/f-{i}.bin", 100, now=NOW), n
    )
    ok = [r for s, r in results if s == "ok"]
    errs = [r for s, r in results if s == "err"]
    assert len(ok) == 10 and len(errs) == 2
    assert all(isinstance(e, LimitExceededError) and e.code == "storage_limit_exceeded" for e in errs)
    ent = ent_row("org_a")
    assert ent["storage_used_bytes"] == 1000 == ent["storage_limit_bytes"]
    assert count("storage_objects", "org_id='org_a' AND status='active'") == 10
    global_invariants()
    record_property("elapsed_seconds", round(elapsed, 4))


def test_concurrent_storage_uploads_with_uneven_sizes(record_property):
    ctx = active_org("org_a", "base_standard")
    entitlements.admin_set_limits(ctx["owner"], storage_limit_bytes=1000, now=NOW)
    results, elapsed = run_parallel(
        lambda i: entitlements.upload_object(ctx["owner"], f"docs/uneven-{i}.bin", 300, now=NOW), 8
    )
    ok = [r for s, r in results if s == "ok"]
    errs = [r for s, r in results if s == "err"]
    assert len(ok) == 3 and len(errs) == 5
    assert all(isinstance(e, LimitExceededError) for e in errs)
    assert ent_row("org_a")["storage_used_bytes"] == 900
    assert count("storage_objects", "org_id='org_a'") == 3
    global_invariants()
    record_property("elapsed_seconds", round(elapsed, 4))


def test_concurrent_ai_consumption_never_overdraws(record_property):
    ctx = active_org("org_a", "base_standard")  # summarize limit 20
    n = 30
    results, elapsed = run_parallel(
        lambda i: entitlements.consume_ai(ctx["owner"], "summarize", units=1, idempotency_key=f"ai-race-{i}", now=NOW), n
    )
    ok = [r for s, r in results if s == "ok"]
    errs = [r for s, r in results if s == "err"]
    assert len(ok) == 20 and len(errs) == 10
    assert all(isinstance(e, LimitExceededError) and e.code == "ai_limit_exceeded" for e in errs), errs
    win = rows("SELECT * FROM ai_usage_windows WHERE org_id='org_a' AND feature='summarize'")[0]
    assert win["used_units"] == 20 == win["limit_units"]
    assert count("ai_usage_charges", "org_id='org_a' AND feature='summarize'") == 20
    assert sorted(r["remaining_units"] for r in ok) == list(range(0, 20))
    global_invariants()
    record_property("elapsed_seconds", round(elapsed, 4))


def test_concurrent_same_ai_idempotency_key_deducts_once(record_property):
    ctx = active_org("org_a", "base_standard")
    n = 8
    results, elapsed = run_parallel(
        lambda i: entitlements.consume_ai(ctx["owner"], "summarize", units=3, idempotency_key="same-op", now=NOW), n
    )
    assert all(s == "ok" for s, _ in results), results
    outs = [r for _, r in results]
    assert len({o["charge_id"] for o in outs}) == 1
    assert sum(1 for o in outs if o["replayed"] is False) == 1
    assert all(o["used_units"] == 3 for o in outs)
    assert count("ai_usage_charges", "org_id='org_a'") == 1
    assert rows("SELECT used_units FROM ai_usage_windows WHERE org_id='org_a'")[0]["used_units"] == 3
    global_invariants()
    record_property("elapsed_seconds", round(elapsed, 4))


def test_concurrent_duplicate_webhook_same_event_activates_once(record_property):
    ctx = new_org("org_a")
    out = payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="hook-race", now=NOW)
    payload = callback_for(out["id"], event_id="evt-race-1", txn_ref="TXN-RACE-1", now=NOW)
    n = 8
    results, elapsed = run_parallel(lambda i: payments.handle_provider_callback("mock", payload, now=NOW), n)
    assert all(s == "ok" for s, _ in results), results
    outcomes = [r["outcome"] for _, r in results]
    assert outcomes.count("applied") == 1 and outcomes.count("duplicate") == n - 1, outcomes
    assert rows("SELECT status FROM payments WHERE id=%s", (out["id"],))[0]["status"] == "confirmed"
    assert count("payment_confirmations") == 1
    assert count("revenue_entries", "kind='confirmed'") == 1
    assert count("subscriptions", "org_id='org_a' AND status='active'") == 1
    assert count("provider_events", "provider_event_id='evt-race-1'") == 1
    assert count("provider_events", "outcome='applied'") == 1
    assert ent_row("org_a")["seats_used"] == 0
    global_invariants()
    record_property("elapsed_seconds", round(elapsed, 4))


def test_concurrent_distinct_events_for_same_payment_confirm_once(record_property):
    ctx = new_org("org_a")
    out = payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="hook-multi", now=NOW)
    payloads = [
        callback_for(out["id"], event_id=f"evt-multi-{i}", txn_ref=f"TXN-MULTI-{i}", now=NOW) for i in range(8)
    ]
    results, elapsed = run_parallel(lambda i: payments.handle_provider_callback("mock", payloads[i], now=NOW), 8)
    applied = [r for s, r in results if s == "ok"]
    rejected = [r for s, r in results if s == "err"]
    assert len(applied) == 1 and applied[0]["outcome"] == "applied"
    assert len(rejected) == 7
    assert all(isinstance(e, CallbackRejected) and e.reason in ("duplicate_payment", "txn_ref_conflict") for e in rejected), rejected
    assert rows("SELECT status FROM payments WHERE id=%s", (out["id"],))[0]["status"] == "confirmed"
    assert count("payment_confirmations") == 1
    assert count("revenue_entries", "kind='confirmed'") == 1
    assert count("subscriptions", "org_id='org_a' AND status='active'") == 1
    assert count("org_entitlements", "org_id='org_a'") == 1
    assert count("provider_events", "outcome='applied'") == 1
    assert count("provider_events", "outcome='rejected'") == 7
    global_invariants()
    record_property("elapsed_seconds", round(elapsed, 4))


def test_concurrent_two_pending_payments_same_subscription_activate_once():
    ctx = new_org("org_a")
    out = payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="dual-1", now=NOW)
    sub_id = out["subscription_id"]
    second_id = str(uuid.uuid4())
    order_ref = f"MOCK-ORD-{uuid.uuid4().hex[:20].upper()}"

    def insert_second(cur):
        cur.execute(
            "INSERT INTO payments (id, org_id, subscription_id, purpose, plan_code, billing_periods, amount_minor, "
            "currency, description, status, provider, provider_order_ref, idempotency_key, created_by, expires_at, "
            "created_at, updated_at) VALUES (%s,'org_a',%s,'purchase','base_standard',1,199000,'VND','synthetic duplicate',"
            "'pending','mock',%s,'dual-2',%s,%s,%s,%s)",
            (second_id, sub_id, order_ref, ctx["owner"], NOW + timedelta(minutes=15), NOW, NOW),
        )
    db.run_tx(insert_second)

    p1 = callback_for(out["id"], event_id="evt-dual-1", txn_ref="TXN-DUAL-1", now=NOW)
    p2 = callback_for(second_id, event_id="evt-dual-2", txn_ref="TXN-DUAL-2", now=NOW)
    payloads = [p1, p2]
    results, _ = run_parallel(lambda i: payments.handle_provider_callback("mock", payloads[i], now=NOW), 2)
    applied = [r for s, r in results if s == "ok"]
    rejected = [r for s, r in results if s == "err"]
    assert len(applied) == 1 and len(rejected) == 1
    assert isinstance(rejected[0], CallbackRejected) and rejected[0].reason == "invalid_subscription_state"
    winner_id = applied[0]["payment_id"]
    loser_id = second_id if winner_id == out["id"] else out["id"]
    assert rows("SELECT status FROM payments WHERE id=%s", (winner_id,))[0]["status"] == "confirmed"
    assert rows("SELECT status FROM payments WHERE id=%s", (loser_id,))[0]["status"] == "pending"
    assert count("payment_confirmations") == 1
    assert count("revenue_entries", "kind='confirmed'") == 1
    assert count("subscriptions", "org_id='org_a' AND status='active'") == 1
    assert count("subscriptions", "org_id='org_a'") == 1
    global_invariants()


def test_concurrent_checkout_same_idempotency_key_creates_one_payment():
    ctx = new_org("org_a")
    results, _ = run_parallel(
        lambda i: payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key="same-checkout", now=NOW), 8
    )
    assert all(s == "ok" for s, _ in results), results
    ids = {r["id"] for _, r in results}
    assert len(ids) == 1
    assert sum(1 for _, r in results if r["replayed"] is False) == 1
    assert count("payments") == 1 and count("subscriptions") == 1
    assert count("audit_log", "action='checkout_created'") == 1
    global_invariants()


def test_concurrent_checkout_distinct_keys_allows_only_one_pending():
    ctx = new_org("org_a")
    results, _ = run_parallel(
        lambda i: payments.create_checkout(ctx["owner"], "base_standard", "purchase", idempotency_key=f"ck-{i}", now=NOW), 8
    )
    ok = [r for s, r in results if s == "ok"]
    errs = [r for s, r in results if s == "err"]
    assert len(ok) == 1 and len(errs) == 7
    assert all(isinstance(e, InvalidStateError) and e.code in ("checkout_in_progress", "already_subscribed") for e in errs), errs
    assert count("payments") == 1
    assert count("subscriptions", "org_id='org_a' AND status='pending_payment'") == 1
    global_invariants()


def test_concurrent_quota_contention_is_isolated_per_tenant():
    a = active_org("org_a", "base_standard")  # seats 3
    b = active_org("org_b", "base_plus")      # seats 8
    entitlements.admin_set_limits(b["owner"], seat_limit=5, now=NOW)
    barrier = threading.Barrier(12)
    started = time.perf_counter()

    def worker(i):
        ctx = a if i % 2 == 0 else b
        barrier.wait(timeout=30)
        try:
            return ("ok", entitlements.add_member(ctx["owner"], f"emp-{i}", now=NOW))
        except Exception as exc:  # noqa: BLE001
            return ("err", exc)

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(worker, range(12)))
    elapsed = time.perf_counter() - started
    ok_a = [r for i, (s, r) in enumerate(results) if s == "ok" and i % 2 == 0]
    ok_b = [r for i, (s, r) in enumerate(results) if s == "ok" and i % 2 == 1]
    assert len(ok_a) == 3 and len(ok_b) == 5
    assert ent_row("org_a")["seats_used"] == 3
    assert ent_row("org_b")["seats_used"] == 5
    # every granted seat belongs to the right tenant (even threads -> org_a, odd -> org_b)
    a_members = [r["member_id"] for r in rows("SELECT member_id FROM seat_members WHERE org_id='org_a' AND status='active'")]
    b_members = [r["member_id"] for r in rows("SELECT member_id FROM seat_members WHERE org_id='org_b' AND status='active'")]
    assert len(a_members) == 3 and len(b_members) == 5 and len(set(a_members + b_members)) == 8
    assert all(int(m.split("-")[1]) % 2 == 0 for m in a_members)
    assert all(int(m.split("-")[1]) % 2 == 1 for m in b_members)
    assert count("seat_members", "org_id='org_a'") == 3 and count("seat_members", "org_id='org_b'") == 5
    global_invariants()
    assert elapsed >= 0


def test_concurrent_confirm_and_reject_on_same_debt_only_one_wins():
    c = new_org("org_cred")
    d = new_org("org_debt")
    debt = debts.create_debt(c["creditor"], d["org_id"], 5000, "VND", "Race synthetic debt", "2027-01-15", now=NOW)
    debts.submit_proof(d["debtor"], debt["id"], "synthetic:proof-race", now=NOW)

    def act(i):
        if i % 2 == 0:
            return debts.confirm_debt(c["creditor"], debt["id"], now=NOW)
        return debts.reject_debt(c["creditor"], debt["id"], "synthetic race reject", now=NOW)

    results, _ = run_parallel(act, 2)
    ok = [r for s, r in results if s == "ok"]
    errs = [r for s, r in results if s == "err"]
    assert len(ok) == 1 and len(errs) == 1
    assert isinstance(errs[0], InvalidStateError)
    final = debts.get_debt(c["creditor"], debt["id"])
    assert final["status"] in ("confirmed", "payment_pending")
    decided = [h for h in final["history"] if h["action"] in ("confirmed", "rejected")]
    assert len(decided) == 1
    proofs_decided = [p for p in final["proofs"] if p["status"] in ("accepted", "rejected")]
    assert len(proofs_decided) == 1
    if final["status"] == "confirmed":
        assert [r["status"] for r in final["reminders"]] == ["stopped", "stopped", "stopped"]
        assert debts.due_reminders(today="2027-02-01") == []
    else:
        assert [r["status"] for r in final["reminders"]] == ["scheduled", "scheduled", "scheduled"]
