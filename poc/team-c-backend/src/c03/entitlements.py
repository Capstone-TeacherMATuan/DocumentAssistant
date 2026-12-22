"""Entitlement and quota enforcement: seats, storage, AI allowances, features.

Locking strategy (explained in experiments/C03/adr.md):
  * Every mutating operation locks the org's active subscription row FOR UPDATE
    first, then the org_entitlements row FOR UPDATE (fixed lock order).
  * CHECK constraints (seats_used <= seat_limit, storage_used_bytes <=
    storage_limit_bytes, used_units <= limit_units) are backstops.
  * AI windows have one row per (org, feature, month) locked FOR UPDATE; each
    consumption is a ledger row unique per (org, idempotency_key).
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Callable

from . import db
from .common import (
    audit,
    expire_due_subscriptions,
    get_actor,
    is_org_admin,
    noop_fault,
    require_active_entitlement,
    require_org_admin,
    resolve_now,
    to_dict,
)
from .errors import (
    AccessDeniedError,
    DuplicateError,
    InvalidStateError,
    LimitExceededError,
    NotFoundError,
    ValidationError,
)

MEMBER_ID_RE = re.compile(r"^[A-Za-z0-9._@:-]{1,128}$")
OBJECT_KEY_RE = re.compile(r"^[A-Za-z0-9._/-]{1,256}$")
FEATURE_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
MAX_AI_UNITS_PER_CALL = 1000


def month_window(now: datetime) -> tuple[datetime, datetime]:
    start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
    if now.month == 12:
        end = datetime(now.year + 1, 1, 1, tzinfo=timezone.utc)
    else:
        end = datetime(now.year, now.month + 1, 1, tzinfo=timezone.utc)
    return start, end


def _touched_org(actor_id: str) -> str:
    return db.run_tx(lambda cur: get_actor(cur, actor_id)["org_id"])


def get_entitlements(actor_id: str, now: datetime | None = None) -> dict:
    now = resolve_now(now)
    org_id = _touched_org(actor_id)
    expire_due_subscriptions(now)

    def op(cur):
        actor = get_actor(cur, actor_id)
        cur.execute(
            "SELECT s.id, s.plan_code, s.status, s.term_start, s.term_end, p.tier, p.name AS plan_name, "
            "p.restricted_features AS plan_features "
            "FROM subscriptions s JOIN plans p ON p.code=s.plan_code "
            "WHERE s.org_id=%s AND s.status='active'",
            (org_id,),
        )
        sub = cur.fetchone()
        cur.execute("SELECT * FROM org_entitlements WHERE org_id=%s", (org_id,))
        ent = cur.fetchone()
        if sub is None or ent is None:
            return {"org_id": org_id, "active": False, "plan_code": None, "seats": None, "storage": None,
                    "ai": {}, "restricted_features": {}}
        start, end = month_window(now)
        window = {"period_start": start, "period_end": end, "actor_checked": actor["id"]}
        ai = {}
        for feature, limit in (ent["ai_limits"] or {}).items():
            cur.execute(
                "SELECT used_units, limit_units FROM ai_usage_windows WHERE org_id=%s AND feature=%s AND period_start=%s",
                (org_id, feature, start),
            )
            w = cur.fetchone()
            used = int(w["used_units"]) if w else 0
            wlimit = int(w["limit_units"]) if w else int(limit)
            ai[feature] = {"used": used, "limit": wlimit, "remaining": max(0, wlimit - used)}
        return {
            "org_id": org_id,
            "active": True,
            "subscription_id": str(sub["id"]),
            "plan_code": sub["plan_code"],
            "plan_name": sub["plan_name"],
            "tier": sub["tier"],
            "term_start": sub["term_start"],
            "term_end": sub["term_end"],
            "seats": {
                "used": int(ent["seats_used"]),
                "limit": int(ent["seat_limit"]),
                "remaining": int(ent["seat_limit"]) - int(ent["seats_used"]),
            },
            "storage": {
                "used_bytes": int(ent["storage_used_bytes"]),
                "limit_bytes": int(ent["storage_limit_bytes"]),
                "remaining_bytes": int(ent["storage_limit_bytes"]) - int(ent["storage_used_bytes"]),
            },
            "ai": ai,
            "ai_period": ent["ai_period"],
            "restricted_features": dict(ent["restricted_features"] or {}),
            **window,
        }
    return db.run_tx(op)


def check_feature(actor_id: str, feature: str, now: datetime | None = None) -> dict:
    now = resolve_now(now)
    if not isinstance(feature, str) or not FEATURE_RE.match(feature):
        raise ValidationError("invalid feature name", code="invalid_feature")
    org_id = _touched_org(actor_id)
    expire_due_subscriptions(now)

    def op(cur):
        actor = get_actor(cur, actor_id)
        cur.execute(
            "SELECT s.id, s.status, s.term_end, p.tier, p.restricted_features "
            "FROM subscriptions s JOIN plans p ON p.code=s.plan_code "
            "WHERE s.org_id=%s AND s.status='active'",
            (org_id,),
        )
        sub = cur.fetchone()
        if sub is None or sub["term_end"] <= now:
            raise InvalidStateError("an active subscription is required", code="subscription_required")
        allowed = bool((sub["restricted_features"] or {}).get(feature) is True) if sub["tier"] == "extended" else False
        if not allowed:
            raise AccessDeniedError(
                f"feature '{feature}' is not entitled on this plan", code="feature_not_entitled"
            )
        audit(cur, org_id, actor["id"], "feature_checked", "feature", feature, {"allowed": True})
        return {"org_id": org_id, "feature": feature, "allowed": True, "tier": sub["tier"]}
    return db.run_tx(op)


def admin_set_limits(
    actor_id: str,
    *,
    seat_limit: int | None = None,
    storage_limit_bytes: int | None = None,
    target_org_id: str | None = None,
    now: datetime | None = None,
    _fault: Callable[[str], None] | None = None,
) -> dict:
    """Fixture admin config (FR2-D09-09/-11): an org admin may tune limits.

    This is a config operation for testing plan limits, NOT a full admin console.
    """
    now = resolve_now(now)
    _fault = _fault or noop_fault
    if seat_limit is None and storage_limit_bytes is None:
        raise ValidationError("seat_limit or storage_limit_bytes is required", code="no_changes")
    if seat_limit is not None and (isinstance(seat_limit, bool) or not isinstance(seat_limit, int) or seat_limit < 1):
        raise ValidationError("seat_limit must be an integer >= 1", code="invalid_seat_limit")
    if storage_limit_bytes is not None and (
        isinstance(storage_limit_bytes, bool) or not isinstance(storage_limit_bytes, int) or storage_limit_bytes < 0
    ):
        raise ValidationError("storage_limit_bytes must be an integer >= 0", code="invalid_storage_limit")
    org_hint = _touched_org(actor_id)
    expire_due_subscriptions(now)

    def op(cur):
        actor = get_actor(cur, actor_id)
        require_org_admin(actor)
        target = target_org_id or actor["org_id"]
        if target != actor["org_id"]:
            raise AccessDeniedError("admins may only configure their own organization", code="cross_tenant_denied")
        require_active_entitlement(cur, target, now)
        cur.execute("SELECT * FROM org_entitlements WHERE org_id=%s FOR UPDATE", (target,))
        ent = cur.fetchone()
        new_seats = ent["seat_limit"] if seat_limit is None else seat_limit
        new_storage = ent["storage_limit_bytes"] if storage_limit_bytes is None else storage_limit_bytes
        if new_seats < ent["seats_used"]:
            raise ValidationError("seat_limit cannot be lower than seats currently used", code="limit_below_usage")
        if new_storage < ent["storage_used_bytes"]:
            raise ValidationError(
                "storage_limit_bytes cannot be lower than storage currently used", code="limit_below_usage"
            )
        cur.execute(
            "UPDATE org_entitlements SET seat_limit=%s, storage_limit_bytes=%s, updated_at=%s WHERE org_id=%s RETURNING *",
            (new_seats, new_storage, now, target),
        )
        updated = to_dict(cur.fetchone())
        _fault("after_limit_update")
        audit(cur, target, actor["id"], "admin_set_limits", "org_entitlements", target, {
            "seat_limit": new_seats, "storage_limit_bytes": new_storage,
        })
        return updated
    return db.run_tx(op)


# ---------------------------------------------------------------------------
# Seats
# ---------------------------------------------------------------------------

def add_member(
    actor_id: str,
    member_id: str,
    member_role: str = "member",
    *,
    now: datetime | None = None,
    _fault: Callable[[str], None] | None = None,
) -> dict:
    now = resolve_now(now)
    _fault = _fault or noop_fault
    if not isinstance(member_id, str) or not MEMBER_ID_RE.match(member_id):
        raise ValidationError("invalid member_id", code="invalid_member_id")
    if member_role not in ("admin", "member"):
        raise ValidationError("member_role must be admin or member", code="invalid_member_role")
    org_id = _touched_org(actor_id)
    expire_due_subscriptions(now)

    def op(cur):
        actor = get_actor(cur, actor_id)
        require_org_admin(actor)
        sub, ent = require_active_entitlement(cur, actor["org_id"], now)
        if ent["seats_used"] >= ent["seat_limit"]:
            raise LimitExceededError("seat limit reached", code="seat_limit_exceeded")
        try:
            cur.execute(
                "INSERT INTO seat_members (org_id, member_id, member_role, status, added_by, added_at) "
                "VALUES (%s,%s,%s,'active',%s,%s) RETURNING *",
                (actor["org_id"], member_id, member_role, actor_id, now),
            )
        except db.psycopg2.errors.UniqueViolation as exc:
            raise DuplicateError("member already has an active seat", code="member_already_active") from exc
        seat = dict(cur.fetchone())
        _fault("after_member_insert")
        cur.execute(
            "UPDATE org_entitlements SET seats_used = seats_used + 1, updated_at=%s WHERE org_id=%s "
            "AND seats_used < seat_limit RETURNING seats_used, seat_limit",
            (now, actor["org_id"]),
        )
        counter = cur.fetchone()
        if counter is None:
            raise LimitExceededError("seat limit reached", code="seat_limit_exceeded")
        _fault("after_counter_update")
        audit(cur, actor["org_id"], actor_id, "member_added", "seat_member", seat["id"], {"member_id": member_id})
        return {
            "org_id": actor["org_id"], "member_id": member_id, "member_role": member_role,
            "status": "active", "seats_used": int(counter["seats_used"]), "seat_limit": int(counter["seat_limit"]),
            "subscription_id": str(sub["id"]),
        }
    return db.run_tx(op)


def remove_member(
    actor_id: str,
    member_id: str,
    *,
    now: datetime | None = None,
    _fault: Callable[[str], None] | None = None,
) -> dict:
    now = resolve_now(now)
    _fault = _fault or noop_fault
    if not isinstance(member_id, str) or not MEMBER_ID_RE.match(member_id):
        raise ValidationError("invalid member_id", code="invalid_member_id")
    org_id = _touched_org(actor_id)
    expire_due_subscriptions(now)

    def op(cur):
        actor = get_actor(cur, actor_id)
        require_org_admin(actor)
        require_active_entitlement(cur, actor["org_id"], now)
        cur.execute(
            "SELECT * FROM seat_members WHERE org_id=%s AND member_id=%s AND status='active' FOR UPDATE",
            (actor["org_id"], member_id),
        )
        seat = cur.fetchone()
        if seat is None:
            raise NotFoundError("no active seat for member", code="member_not_found")
        cur.execute(
            "UPDATE seat_members SET status='removed', removed_at=%s WHERE id=%s", (now, seat["id"])
        )
        _fault("after_member_removed")
        cur.execute(
            "UPDATE org_entitlements SET seats_used = seats_used - 1, updated_at=%s WHERE org_id=%s RETURNING seats_used, seat_limit",
            (now, actor["org_id"]),
        )
        counter = cur.fetchone()
        audit(cur, actor["org_id"], actor_id, "member_removed", "seat_member", seat["id"], {"member_id": member_id})
        return {
            "org_id": actor["org_id"], "member_id": member_id, "status": "removed",
            "seats_used": int(counter["seats_used"]), "seat_limit": int(counter["seat_limit"]),
        }
    return db.run_tx(op)


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------

def _storage_view(ent: dict, **extra) -> dict:
    return {
        "storage_used_bytes": int(ent["storage_used_bytes"]),
        "storage_limit_bytes": int(ent["storage_limit_bytes"]),
        **extra,
    }


def upload_object(
    actor_id: str,
    object_key: str,
    size_bytes: int,
    *,
    now: datetime | None = None,
    _fault: Callable[[str], None] | None = None,
) -> dict:
    now = resolve_now(now)
    _fault = _fault or noop_fault
    if not isinstance(object_key, str) or not OBJECT_KEY_RE.match(object_key):
        raise ValidationError("invalid object_key", code="invalid_object_key")
    if isinstance(size_bytes, bool) or not isinstance(size_bytes, int) or size_bytes <= 0:
        raise ValidationError("size_bytes must be a positive integer", code="invalid_size")
    org_id = _touched_org(actor_id)
    expire_due_subscriptions(now)

    def op(cur):
        actor = get_actor(cur, actor_id)
        sub, ent = require_active_entitlement(cur, actor["org_id"], now)
        cur.execute(
            "SELECT * FROM storage_objects WHERE org_id=%s AND object_key=%s FOR UPDATE",
            (actor["org_id"], object_key),
        )
        existing = cur.fetchone()
        if existing is not None:
            if existing["status"] == "active" and int(existing["size_bytes"]) == size_bytes:
                view = to_dict(existing)
                view.update(_storage_view(ent, replayed=True, subscription_id=str(sub["id"])))
                return view
            raise DuplicateError("object_key already exists with different size or was released", code="object_key_conflict")
        projected = int(ent["storage_used_bytes"]) + size_bytes
        if projected > int(ent["storage_limit_bytes"]):
            raise LimitExceededError(
                f"storage limit exceeded: {projected} > {int(ent['storage_limit_bytes'])} bytes",
                code="storage_limit_exceeded",
            )
        cur.execute(
            "INSERT INTO storage_objects (org_id, object_key, size_bytes, status, uploaded_by, created_at) "
            "VALUES (%s,%s,%s,'active',%s,%s) RETURNING *",
            (actor["org_id"], object_key, size_bytes, actor_id, now),
        )
        obj = dict(cur.fetchone())
        _fault("after_object_insert")
        cur.execute(
            "UPDATE org_entitlements SET storage_used_bytes = storage_used_bytes + %s, updated_at=%s "
            "WHERE org_id=%s AND storage_used_bytes + %s <= storage_limit_bytes RETURNING storage_used_bytes, storage_limit_bytes",
            (size_bytes, now, actor["org_id"], size_bytes),
        )
        counter = cur.fetchone()
        if counter is None:
            raise LimitExceededError("storage limit exceeded", code="storage_limit_exceeded")
        _fault("after_counter_update")
        audit(cur, actor["org_id"], actor_id, "storage_uploaded", "storage_object", obj["id"],
              {"object_key": object_key, "size_bytes": size_bytes})
        view = to_dict(obj)
        view.update(_storage_view(counter, replayed=False, subscription_id=str(sub["id"])))
        return view
    return db.run_tx(op)


def release_object(
    actor_id: str,
    object_key: str,
    *,
    now: datetime | None = None,
    _fault: Callable[[str], None] | None = None,
) -> dict:
    now = resolve_now(now)
    _fault = _fault or noop_fault
    if not isinstance(object_key, str) or not OBJECT_KEY_RE.match(object_key):
        raise ValidationError("invalid object_key", code="invalid_object_key")
    org_id = _touched_org(actor_id)
    expire_due_subscriptions(now)

    def op(cur):
        actor = get_actor(cur, actor_id)
        sub, ent = require_active_entitlement(cur, actor["org_id"], now)
        cur.execute(
            "SELECT * FROM storage_objects WHERE org_id=%s AND object_key=%s FOR UPDATE",
            (actor["org_id"], object_key),
        )
        obj = cur.fetchone()
        if obj is None:
            raise NotFoundError("storage object not found", code="object_not_found")
        if obj["status"] == "released":
            raise InvalidStateError("storage object already released", code="object_already_released")
        cur.execute(
            "UPDATE storage_objects SET status='released', released_at=%s WHERE id=%s RETURNING *",
            (now, obj["id"]),
        )
        released = dict(cur.fetchone())
        _fault("after_object_update")
        cur.execute(
            "UPDATE org_entitlements SET storage_used_bytes = storage_used_bytes - %s, updated_at=%s WHERE org_id=%s "
            "RETURNING storage_used_bytes, storage_limit_bytes",
            (int(obj["size_bytes"]), now, actor["org_id"]),
        )
        counter = cur.fetchone()
        _fault("after_counter_update")
        audit(cur, actor["org_id"], actor_id, "storage_released", "storage_object", obj["id"],
              {"object_key": object_key, "size_bytes": int(obj["size_bytes"])})
        view = to_dict(released)
        view.update(_storage_view(counter, subscription_id=str(sub["id"])))
        return view
    return db.run_tx(op)


# ---------------------------------------------------------------------------
# AI allowance
# ---------------------------------------------------------------------------

def consume_ai(
    actor_id: str,
    feature: str,
    *,
    units: int = 1,
    idempotency_key: str | None = None,
    now: datetime | None = None,
    _fault: Callable[[str], None] | None = None,
) -> dict:
    now = resolve_now(now)
    _fault = _fault or noop_fault
    if not isinstance(feature, str) or not FEATURE_RE.match(feature):
        raise ValidationError("invalid feature name", code="invalid_feature")
    if isinstance(units, bool) or not isinstance(units, int) or not (1 <= units <= MAX_AI_UNITS_PER_CALL):
        raise ValidationError(f"units must be an integer 1..{MAX_AI_UNITS_PER_CALL}", code="invalid_units")
    if not isinstance(idempotency_key, str) or not (1 <= len(idempotency_key) <= 128):
        raise ValidationError("idempotency_key is required", code="invalid_idempotency_key")
    org_id = _touched_org(actor_id)
    expire_due_subscriptions(now)

    def op(cur):
        actor = get_actor(cur, actor_id)
        sub, ent = require_active_entitlement(cur, actor["org_id"], now)
        ai_limits = dict(ent["ai_limits"] or {})
        if feature not in ai_limits:
            raise AccessDeniedError(
                f"AI feature '{feature}' is not included in this plan", code="feature_not_entitled"
            )
        cur.execute(
            "SELECT * FROM ai_usage_charges WHERE org_id=%s AND idempotency_key=%s",
            (actor["org_id"], idempotency_key),
        )
        existing = cur.fetchone()
        if existing is not None:
            if existing["feature"] != feature or int(existing["units"]) != units:
                raise DuplicateError("idempotency_key reused with different parameters", code="idempotency_conflict")
            win = _get_window(cur, existing["window_id"])
            return _ai_view(win, feature=feature, units=units, replayed=True, charge_id=str(existing["id"]))
        start, end = month_window(now)
        limit = int(ai_limits[feature])
        cur.execute(
            "INSERT INTO ai_usage_windows (org_id, feature, period_start, period_end, limit_units, used_units) "
            "VALUES (%s,%s,%s,%s,%s,0) ON CONFLICT (org_id, feature, period_start) DO NOTHING",
            (actor["org_id"], feature, start, end, limit),
        )
        cur.execute(
            "SELECT * FROM ai_usage_windows WHERE org_id=%s AND feature=%s AND period_start=%s FOR UPDATE",
            (actor["org_id"], feature, start),
        )
        win = cur.fetchone()
        if win["limit_units"] != limit:
            cur.execute("UPDATE ai_usage_windows SET limit_units=%s, updated_at=%s WHERE id=%s RETURNING *",
                        (limit, now, win["id"]))
            win = cur.fetchone()
        used = int(win["used_units"])
        if used + units > int(win["limit_units"]):
            raise LimitExceededError(
                f"AI allowance exceeded for '{feature}': {used + units} > {int(win['limit_units'])}",
                code="ai_limit_exceeded",
            )
        cur.execute(
            "UPDATE ai_usage_windows SET used_units = used_units + %s, updated_at=%s WHERE id=%s RETURNING *",
            (units, now, win["id"]),
        )
        win = cur.fetchone()
        _fault("after_counter_update")
        cur.execute(
            "INSERT INTO ai_usage_charges (org_id, feature, window_id, units, idempotency_key, created_at) "
            "VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
            (actor["org_id"], feature, win["id"], units, idempotency_key, now),
        )
        charge_id = str(cur.fetchone()["id"])
        _fault("after_charge_insert")
        audit(cur, actor["org_id"], actor_id, "ai_consumed", "ai_usage_window", win["id"],
              {"feature": feature, "units": units, "idempotency_key": idempotency_key})
        return _ai_view(win, feature=feature, units=units, replayed=False, charge_id=charge_id)

    return db.run_tx(op)


def _get_window(cur, window_id) -> dict:
    cur.execute("SELECT * FROM ai_usage_windows WHERE id=%s", (window_id,))
    return dict(cur.fetchone())


def _ai_view(win: dict, *, feature: str, units: int, replayed: bool, charge_id: str) -> dict:
    limit = int(win["limit_units"])
    used = int(win["used_units"])
    return {
        "org_id": win["org_id"],
        "feature": feature,
        "units": units,
        "used_units": used,
        "limit_units": limit,
        "remaining_units": max(0, limit - used),
        "period_start": win["period_start"],
        "period_end": win["period_end"],
        "replayed": replayed,
        "charge_id": charge_id,
    }
