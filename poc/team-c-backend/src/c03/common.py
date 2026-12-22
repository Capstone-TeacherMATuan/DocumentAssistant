"""Shared helpers for C03 services (identity fixtures, audit, expiry, locks)."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any

from . import db
from .errors import AccessDeniedError, InvalidStateError, ValidationError

ORG_ADMIN_ROLES = {"owner", "admin"}
FINANCE_ROLES = {"owner", "admin", "finance"}
CREDITOR_ROLES = {"owner", "admin", "finance", "creditor_user"}
DEBTOR_ROLES = {"owner", "admin", "debtor_user"}
ALL_ROLES = {"owner", "admin", "member", "finance", "creditor_user", "debtor_user"}


def noop_fault(_point: str) -> None:
    """Default for the test-only fault-injection seam."""
    return None


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def resolve_now(now: datetime | None) -> datetime:
    if now is None:
        return now_utc()
    if now.tzinfo is None:
        raise ValidationError("now must be timezone-aware", code="invalid_timestamp")
    return now.astimezone(timezone.utc)


def as_uuid(value: Any, field: str = "id") -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, AttributeError, TypeError) as exc:
        raise ValidationError(f"invalid {field}", code="invalid_id") from exc


def as_date(value: Any, field: str = "due_date") -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise ValidationError(f"invalid {field}", code="invalid_date") from exc
    raise ValidationError(f"invalid {field}", code="invalid_date")


def _jsonable(value: Any) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return value


def to_dict(row: Any) -> Any:
    if row is None:
        return None
    if isinstance(row, dict):
        return {k: _jsonable(v) for k, v in row.items()}
    return _jsonable(row)


def get_actor(cur, actor_id: str) -> dict:
    """C02 substitute: actor identity comes from fixture rows, never from claims."""
    cur.execute("SELECT * FROM app_actors WHERE id = %s", (actor_id,))
    actor = cur.fetchone()
    if actor is None:
        raise AccessDeniedError("unknown actor", code="actor_not_found")
    return dict(actor)


def is_org_admin(actor: dict) -> bool:
    return bool(actor["is_org_admin"]) or actor["role"] in ORG_ADMIN_ROLES


def require_org_admin(actor: dict) -> None:
    if not is_org_admin(actor):
        raise AccessDeniedError("organization admin role required", code="admin_required")


def audit(cur, org_id: str, actor_id: str, action: str, entity_type: str, entity_id: str, detail: dict | None = None) -> None:
    cur.execute(
        "INSERT INTO audit_log(org_id, actor_id, action, entity_type, entity_id, detail) VALUES (%s,%s,%s,%s,%s,%s::jsonb)",
        (org_id, actor_id, action, entity_type, str(entity_id), db.psycopg2.extras.Json(detail or {})),
    )


def expire_org_subscriptions_in_tx(cur, org_id: str, now: datetime) -> list[str]:
    """active -> expired when term_end <= now. Safe to call inside a transaction."""
    cur.execute(
        "UPDATE subscriptions SET status='expired', updated_at=%s "
        "WHERE org_id=%s AND status='active' AND term_end <= %s RETURNING id",
        (now, org_id, now),
    )
    rows = cur.fetchall()
    for row in rows:
        cur.execute(
            "INSERT INTO subscription_events(subscription_id, from_status, to_status, reason, created_at) "
            "VALUES (%s,'active','expired','term_ended',%s)",
            (row["id"], now),
        )
    return [str(r["id"]) for r in rows]


def expire_due_subscriptions(now: datetime | None = None, *, org_id: str | None = None) -> list[dict]:
    now = resolve_now(now)

    def op(cur):
        cur.execute(
            "UPDATE subscriptions SET status='expired', updated_at=%s "
            "WHERE status='active' AND term_end <= %s AND (%s IS NULL OR org_id=%s) RETURNING id, org_id",
            (now, now, org_id, org_id),
        )
        rows = cur.fetchall()
        for row in rows:
            cur.execute(
                "INSERT INTO subscription_events(subscription_id, from_status, to_status, reason, created_at) "
                "VALUES (%s,'active','expired','term_ended',%s)",
                (row["id"], now),
            )
        return [to_dict(r) for r in rows]

    return db.run_tx(op)


def lock_entitlement(cur, org_id: str) -> dict:
    cur.execute("SELECT * FROM org_entitlements WHERE org_id=%s FOR UPDATE", (org_id,))
    row = cur.fetchone()
    return dict(row) if row else {}


def require_active_entitlement(cur, org_id: str, now: datetime) -> tuple[dict, dict]:
    """Locks the active subscription row then the entitlement row (fixed order).

    Raises InvalidStateError(subscription_required|subscription_expired).
    """
    cur.execute(
        "SELECT * FROM subscriptions WHERE org_id=%s AND status='active' FOR UPDATE",
        (org_id,),
    )
    sub = cur.fetchone()
    if sub is None:
        raise InvalidStateError("an active subscription is required", code="subscription_required")
    if sub["term_end"] <= now:
        raise InvalidStateError("subscription term has ended", code="subscription_expired")
    ent = lock_entitlement(cur, org_id)
    if not ent:
        raise InvalidStateError("entitlement row missing for active subscription", code="entitlement_missing")
    return dict(sub), ent


def plan_rank(plan: dict) -> tuple[int, int]:
    return (1 if plan["tier"] == "extended" else 0, int(plan["price_minor"]))


def get_plan(cur, plan_code: str) -> dict:
    cur.execute("SELECT * FROM plans WHERE code=%s", (plan_code,))
    row = cur.fetchone()
    if row is None or not row["is_active"]:
        raise ValidationError(f"unknown or inactive plan: {plan_code}", code="plan_not_found")
    return dict(row)
