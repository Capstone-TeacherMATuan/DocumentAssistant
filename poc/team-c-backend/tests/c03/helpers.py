"""Shared synthetic fixtures/helpers for C03 tests. No real data or secrets."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from c03 import db, payments
from c03.providers import build_mock_callback, sign_mock_payload

# Fixed synthetic clock base: 2026-12-22T10:00:00Z
NOW = datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)


def seed_org(org_id: str, actors: list[tuple[str, str, bool]] | None = None) -> None:
    """actors: list of (actor_id, role, is_org_admin)."""
    if actors is None:
        actors = [
            (f"{org_id}_owner", "owner", True),
            (f"{org_id}_finance", "finance", False),
            (f"{org_id}_admin", "admin", True),
            (f"{org_id}_member", "member", False),
            (f"{org_id}_debtor", "debtor_user", False),
            (f"{org_id}_creditor", "creditor_user", False),
        ]

    def op(cur):
        cur.execute("INSERT INTO app_orgs(id, name) VALUES (%s,%s)", (org_id, f"Synthetic {org_id}"))
        for actor_id, role, is_admin in actors:
            cur.execute(
                "INSERT INTO app_actors(id, org_id, role, is_org_admin, display_name) VALUES (%s,%s,%s,%s,%s)",
                (actor_id, org_id, role, is_admin, f"Synthetic {actor_id}"),
            )
    db.run_tx(op)


def new_org(org_id: str) -> dict:
    seed_org(org_id)
    return {
        "org_id": org_id,
        "owner": f"{org_id}_owner",
        "finance": f"{org_id}_finance",
        "admin": f"{org_id}_admin",
        "member": f"{org_id}_member",
        "debtor": f"{org_id}_debtor",
        "creditor": f"{org_id}_creditor",
    }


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


def payment_row(payment_id) -> dict:
    return rows("SELECT * FROM payments WHERE id=%s", (payment_id,))[0]


def callback_for(payment_id, *, event_id: str | None = None, txn_ref: str | None = None, now: datetime = NOW,
                 event_time: datetime | None = None, **overrides) -> dict:
    payment = payment_row(payment_id)
    payload = build_mock_callback(
        payment,
        event_id=event_id or f"evt-{payment_id}",
        txn_ref=txn_ref or f"MOCKTXN-{str(payment_id)[:18]}",
        paid_at=now,
        event_time=event_time or now,
    )
    if overrides:
        # Overrides simulate the provider signing different values (e.g. status=failed).
        payload.update(overrides)
        payload["signature"] = sign_mock_payload(payload)
    return payload


def deliver(payment_id, *, event_id: str | None = None, txn_ref: str | None = None, now: datetime = NOW,
            event_time: datetime | None = None, record_ledger: bool = False, **overrides) -> dict:
    """Sign (mock provider) and deliver a callback for a pending payment."""
    payload = callback_for(payment_id, event_id=event_id, txn_ref=txn_ref, now=now, event_time=event_time, **overrides)
    if record_ledger:
        payments.record_mock_provider_txn(payload)
    return payments.handle_provider_callback("mock", payload, now=now)


def active_org(org_id: str, plan_code: str = "base_standard", *, now: datetime = NOW, billing_periods: int = 1) -> dict:
    """Create org + actors, checkout and confirm a purchase. Returns context."""
    ctx = new_org(org_id)
    checkout = payments.create_checkout(
        ctx["owner"], plan_code, "purchase", billing_periods=billing_periods,
        idempotency_key=f"purchase-{org_id}", now=now,
    )
    result = deliver(checkout["id"], event_id=f"evt-purchase-{org_id}", now=now)
    ctx.update({
        "payment_id": checkout["id"],
        "payment": checkout,
        "result": result,
        "subscription_id": result["subscription_id"],
        "term_end": now + timedelta(days=30 * billing_periods),
    })
    return ctx


def plan(plan_code: str) -> dict:
    return rows("SELECT * FROM plans WHERE code=%s", (plan_code,))[0]


def ent_row(org_id: str) -> dict:
    return rows("SELECT * FROM org_entitlements WHERE org_id=%s", (org_id,))[0]


def count(table: str, where: str = "TRUE", params: tuple = ()) -> int:
    return int(scalar(f"SELECT COUNT(*) FROM {table} WHERE {where}", params))
