"""Shared helpers for standalone C03 concurrency scripts (run inside c03-poc tests image)."""

from __future__ import annotations

import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from c03 import db


def now() -> datetime:
    return datetime.now(timezone.utc)


def uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def seed_org(org_id: str) -> dict:
    actors = [
        (f"{org_id}_owner", "owner", True),
        (f"{org_id}_finance", "finance", False),
        (f"{org_id}_member", "member", False),
        (f"{org_id}_debtor", "debtor_user", False),
        (f"{org_id}_creditor", "creditor_user", False),
    ]

    def op(cur):
        cur.execute("INSERT INTO app_orgs(id, name) VALUES (%s,%s)", (org_id, f"Synthetic {org_id}"))
        for actor_id, role, is_admin in actors:
            cur.execute(
                "INSERT INTO app_actors(id, org_id, role, is_org_admin, display_name) VALUES (%s,%s,%s,%s,%s)",
                (actor_id, org_id, role, is_admin, actor_id),
            )
    db.run_tx(op)
    return {"org_id": org_id, "owner": actors[0][0], "finance": actors[1][0], "member": actors[2][0]}


def scalar(sql: str, params: tuple = ()):
    def op(cur):
        cur.execute(sql, params)
        row = cur.fetchone()
        return list(row.values())[0] if row else None
    return db.run_tx(op)


def rows(sql: str, params: tuple = ()) -> list[dict]:
    def op(cur):
        cur.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]
    return db.run_tx(op)


def run_parallel(fn, n: int) -> tuple[list[dict], float]:
    barrier = threading.Barrier(n)
    started = time.perf_counter()

    def worker(i):
        barrier.wait(timeout=30)
        try:
            return {"index": i, "ok": True, "result": fn(i)}
        except Exception as exc:  # noqa: BLE001 - reported as data
            return {"index": i, "ok": False, "error": type(exc).__name__, "code": getattr(exc, "code", None),
                    "reason": getattr(exc, "reason", None), "message": str(exc)[:200]}

    with ThreadPoolExecutor(max_workers=n) as pool:
        results = list(pool.map(worker, range(n)))
    return results, time.perf_counter() - started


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
    }
    bad = {k: v for k, v in checks.items() if v != 0}
    return {"ok": not bad, "violations": bad, "checks": checks}


def emit(label: str, payload: dict) -> None:
    print(json.dumps({"scenario": label, **payload}, default=str, sort_keys=True), flush=True)
