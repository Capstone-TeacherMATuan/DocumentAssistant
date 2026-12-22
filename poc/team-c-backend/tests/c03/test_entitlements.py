"""Entitlement enforcement: seats, storage, AI allowances, restricted features."""

from datetime import timedelta

import pytest

from c03 import entitlements, payments
from c03.errors import (
    AccessDeniedError,
    DuplicateError,
    InjectedFault,
    InvalidStateError,
    LimitExceededError,
    NotFoundError,
    ValidationError,
)
from helpers import NOW, active_org, count, ent_row, new_org, plan, rows, scalar

MB = 1024 * 1024
DAY = timedelta(days=1)


# ---------------------------------------------------------------------------
# Seats
# ---------------------------------------------------------------------------

def test_seat_limit_enforced_and_usage_reported():
    ctx = active_org("org_a", "base_standard")  # 3 seats
    limit = plan("base_standard")["seat_limit"]
    assert limit == 3
    for i in range(3):
        out = entitlements.add_member(ctx["owner"], f"emp-{i}", now=NOW)
        assert out["seats_used"] == i + 1 and out["seat_limit"] == 3
    with pytest.raises(LimitExceededError) as exc:
        entitlements.add_member(ctx["owner"], "emp-overflow", now=NOW)
    assert exc.value.code == "seat_limit_exceeded"
    ent = ent_row("org_a")
    assert ent["seats_used"] == 3 and ent["seat_limit"] == 3
    assert count("seat_members", "org_id='org_a' AND status='active'") == 3
    assert count("seat_members", "member_id='emp-overflow'") == 0
    view = entitlements.get_entitlements(ctx["owner"], now=NOW)
    assert view["seats"] == {"used": 3, "limit": 3, "remaining": 0}
    # removing frees exactly one seat
    rem = entitlements.remove_member(ctx["owner"], "emp-1", now=NOW)
    assert rem["seats_used"] == 2 and rem["status"] == "removed"
    assert count("seat_members", "member_id='emp-1' AND status='removed'") == 1
    out = entitlements.add_member(ctx["owner"], "emp-new", now=NOW)
    assert out["seats_used"] == 3
    with pytest.raises(LimitExceededError):
        entitlements.add_member(ctx["owner"], "emp-overflow-2", now=NOW)
    assert entitlements.get_entitlements(ctx["owner"], now=NOW)["seats"]["used"] == 3


def test_duplicate_active_member_does_not_consume_seat():
    ctx = active_org("org_a")
    entitlements.add_member(ctx["owner"], "emp-1", now=NOW)
    with pytest.raises(DuplicateError) as exc:
        entitlements.add_member(ctx["owner"], "emp-1", now=NOW)
    assert exc.value.code == "member_already_active"
    assert ent_row("org_a")["seats_used"] == 1
    assert count("seat_members", "org_id='org_a'") == 1
    # after removal the same member can be added again
    entitlements.remove_member(ctx["owner"], "emp-1", now=NOW)
    out = entitlements.add_member(ctx["owner"], "emp-1", member_role="admin", now=NOW)
    assert out["seats_used"] == 1 and out["member_role"] == "admin"


def test_member_management_role_and_input_checks():
    ctx = active_org("org_a")
    with pytest.raises(AccessDeniedError) as exc:
        entitlements.add_member(ctx["member"], "emp-x", now=NOW)
    assert exc.value.code == "admin_required"
    with pytest.raises(AccessDeniedError):
        entitlements.remove_member(ctx["finance"], "emp-x", now=NOW)
    for bad in ("", "has space", "x" * 200, "bad/char"):
        with pytest.raises(ValidationError) as exc:
            entitlements.add_member(ctx["owner"], bad, now=NOW)
        assert exc.value.code == "invalid_member_id"
    with pytest.raises(ValidationError) as exc:
        entitlements.add_member(ctx["owner"], "emp-1", member_role="owner", now=NOW)
    assert exc.value.code == "invalid_member_role"
    with pytest.raises(NotFoundError) as exc:
        entitlements.remove_member(ctx["owner"], "never-added", now=NOW)
    assert exc.value.code == "member_not_found"
    assert ent_row("org_a")["seats_used"] == 0


def test_admin_seat_limit_config_is_admin_only_and_not_below_usage():
    ctx = active_org("org_a")
    b = active_org("org_b")
    entitlements.add_member(ctx["owner"], "emp-1", now=NOW)
    entitlements.add_member(ctx["owner"], "emp-2", now=NOW)
    # lower than current usage is refused
    with pytest.raises(ValidationError) as exc:
        entitlements.admin_set_limits(ctx["owner"], seat_limit=1, now=NOW)
    assert exc.value.code == "limit_below_usage"
    # non-admin refused
    with pytest.raises(AccessDeniedError) as exc:
        entitlements.admin_set_limits(ctx["member"], seat_limit=10, now=NOW)
    assert exc.value.code == "admin_required"
    with pytest.raises(AccessDeniedError) as exc:
        entitlements.admin_set_limits(ctx["finance"], seat_limit=10, now=NOW)
    assert exc.value.code == "admin_required"
    # cross-tenant target refused
    with pytest.raises(AccessDeniedError) as exc:
        entitlements.admin_set_limits(ctx["owner"], seat_limit=10, target_org_id="org_b", now=NOW)
    assert exc.value.code == "cross_tenant_denied"
    assert ent_row("org_b")["seat_limit"] == plan("base_standard")["seat_limit"]
    # valid admin config raises the limit
    updated = entitlements.admin_set_limits(ctx["owner"], seat_limit=5, now=NOW)
    assert updated["seat_limit"] == 5 and updated["seats_used"] == 2
    for i in range(3):
        entitlements.add_member(ctx["owner"], f"extra-{i}", now=NOW)
    with pytest.raises(LimitExceededError):
        entitlements.add_member(ctx["owner"], "extra-overflow", now=NOW)
    with pytest.raises(ValidationError) as exc:
        entitlements.admin_set_limits(ctx["owner"], seat_limit=0, now=NOW)
    assert exc.value.code == "invalid_seat_limit"
    with pytest.raises(ValidationError) as exc:
        entitlements.admin_set_limits(ctx["owner"], now=NOW)
    assert exc.value.code == "no_changes"
    audit = rows("SELECT * FROM audit_log WHERE action='admin_set_limits'")
    assert len(audit) == 1 and audit[0]["org_id"] == "org_a"


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------

def test_storage_usage_release_and_limit_enforced():
    ctx = active_org("org_a", "base_standard")  # 500 MB
    limit = plan("base_standard")["storage_limit_bytes"]
    assert limit == 500 * MB
    o1 = entitlements.upload_object(ctx["owner"], "docs/a.pdf", 300 * MB, now=NOW)
    assert o1["storage_used_bytes"] == 300 * MB and o1["replayed"] is False
    o2 = entitlements.upload_object(ctx["member"], "docs/b.pdf", 200 * MB, now=NOW)
    assert o2["storage_used_bytes"] == 500 * MB
    with pytest.raises(LimitExceededError) as exc:
        entitlements.upload_object(ctx["owner"], "docs/overflow.pdf", 1, now=NOW)
    assert exc.value.code == "storage_limit_exceeded"
    assert count("storage_objects", "object_key='docs/overflow.pdf'") == 0
    assert ent_row("org_a")["storage_used_bytes"] == 500 * MB
    view = entitlements.get_entitlements(ctx["owner"], now=NOW)
    assert view["storage"] == {"used_bytes": 500 * MB, "limit_bytes": 500 * MB, "remaining_bytes": 0}

    rel = entitlements.release_object(ctx["owner"], "docs/a.pdf", now=NOW)
    assert rel["status"] == "released" and rel["storage_used_bytes"] == 200 * MB
    assert rows("SELECT status, released_at FROM storage_objects WHERE object_key='docs/a.pdf'")[0]["released_at"] == NOW
    with pytest.raises(InvalidStateError) as exc:
        entitlements.release_object(ctx["owner"], "docs/a.pdf", now=NOW)
    assert exc.value.code == "object_already_released"
    with pytest.raises(NotFoundError):
        entitlements.release_object(ctx["owner"], "docs/unknown.pdf", now=NOW)
    # released space is reusable, up to the limit again
    o3 = entitlements.upload_object(ctx["owner"], "docs/c.pdf", 300 * MB, now=NOW)
    assert o3["storage_used_bytes"] == 500 * MB
    with pytest.raises(LimitExceededError):
        entitlements.upload_object(ctx["owner"], "docs/one-more-byte.pdf", 1, now=NOW)
    assert ent_row("org_a")["storage_used_bytes"] == 500 * MB
    # released key cannot be silently re-uploaded with a different size
    with pytest.raises(DuplicateError) as exc:
        entitlements.upload_object(ctx["owner"], "docs/a.pdf", 10, now=NOW)
    assert exc.value.code == "object_key_conflict"


def test_storage_idempotent_replay_same_key_same_size():
    ctx = active_org("org_a")
    first = entitlements.upload_object(ctx["owner"], "docs/x.pdf", 100 * MB, now=NOW)
    replay = entitlements.upload_object(ctx["owner"], "docs/x.pdf", 100 * MB, now=NOW)
    assert replay["replayed"] is True and replay["id"] == first["id"]
    assert ent_row("org_a")["storage_used_bytes"] == 100 * MB
    assert count("storage_objects") == 1
    with pytest.raises(DuplicateError) as exc:
        entitlements.upload_object(ctx["owner"], "docs/x.pdf", 100 * MB + 1, now=NOW)
    assert exc.value.code == "object_key_conflict"
    assert ent_row("org_a")["storage_used_bytes"] == 100 * MB
    with pytest.raises(ValidationError) as exc:
        entitlements.upload_object(ctx["owner"], "docs/x.pdf", 0, now=NOW)
    assert exc.value.code == "invalid_size"
    with pytest.raises(ValidationError) as exc:
        entitlements.upload_object(ctx["owner"], "bad key\n", 1, now=NOW)
    assert exc.value.code == "invalid_object_key"


def test_admin_storage_limit_config():
    ctx = active_org("org_a")
    entitlements.upload_object(ctx["owner"], "docs/a.pdf", 400 * MB, now=NOW)
    with pytest.raises(ValidationError) as exc:
        entitlements.admin_set_limits(ctx["owner"], storage_limit_bytes=300 * MB, now=NOW)
    assert exc.value.code == "limit_below_usage"
    updated = entitlements.admin_set_limits(ctx["owner"], storage_limit_bytes=1000 * MB, now=NOW)
    assert updated["storage_limit_bytes"] == 1000 * MB and updated["storage_used_bytes"] == 400 * MB
    entitlements.upload_object(ctx["owner"], "docs/b.pdf", 600 * MB, now=NOW)
    with pytest.raises(LimitExceededError):
        entitlements.upload_object(ctx["owner"], "docs/c.pdf", 1, now=NOW)


# ---------------------------------------------------------------------------
# AI allowances
# ---------------------------------------------------------------------------

def test_ai_allowance_per_feature_usage_and_limit():
    ctx = active_org("org_a", "base_standard")  # summarize 20, extract 5
    r = entitlements.consume_ai(ctx["owner"], "summarize", units=5, idempotency_key="ai-1", now=NOW)
    assert (r["used_units"], r["limit_units"], r["remaining_units"]) == (5, 20, 15)
    assert r["replayed"] is False
    r = entitlements.consume_ai(ctx["member"], "summarize", units=15, idempotency_key="ai-2", now=NOW)
    assert (r["used_units"], r["remaining_units"]) == (20, 0)
    with pytest.raises(LimitExceededError) as exc:
        entitlements.consume_ai(ctx["owner"], "summarize", units=1, idempotency_key="ai-3", now=NOW)
    assert exc.value.code == "ai_limit_exceeded"
    win = rows("SELECT * FROM ai_usage_windows WHERE org_id='org_a' AND feature='summarize'")[0]
    assert win["used_units"] == 20 and win["limit_units"] == 20
    assert count("ai_usage_charges", "org_id='org_a' AND idempotency_key='ai-3'") == 0
    # separate per-feature limit
    r = entitlements.consume_ai(ctx["owner"], "extract", units=5, idempotency_key="ai-ext-1", now=NOW)
    assert (r["used_units"], r["limit_units"], r["remaining_units"]) == (5, 5, 0)
    with pytest.raises(LimitExceededError):
        entitlements.consume_ai(ctx["owner"], "extract", units=1, idempotency_key="ai-ext-2", now=NOW)
    # exceeded request that would partially fit is not partially deducted
    ctx_b = active_org("org_b")
    entitlements.consume_ai(ctx_b["owner"], "extract", units=3, idempotency_key="b-1", now=NOW)
    with pytest.raises(LimitExceededError):
        entitlements.consume_ai(ctx_b["owner"], "extract", units=3, idempotency_key="b-2", now=NOW)
    win_b = rows("SELECT used_units FROM ai_usage_windows WHERE org_id='org_b' AND feature='extract'")[0]
    assert win_b["used_units"] == 3
    assert count("ai_usage_charges", "org_id='org_b'") == 1
    view = entitlements.get_entitlements(ctx_b["owner"], now=NOW)
    assert view["ai"]["extract"] == {"used": 3, "limit": 5, "remaining": 2}
    assert view["ai"]["summarize"] == {"used": 0, "limit": 20, "remaining": 20}
    # windows are per organization
    win_a = rows("SELECT used_units FROM ai_usage_windows WHERE org_id='org_a' AND feature='extract'")[0]
    assert win_a["used_units"] == 5


def test_ai_same_operation_replay_no_double_deduction():
    ctx = active_org("org_a")
    first = entitlements.consume_ai(ctx["owner"], "summarize", units=4, idempotency_key="op-1", now=NOW)
    for _ in range(3):
        replay = entitlements.consume_ai(ctx["owner"], "summarize", units=4, idempotency_key="op-1", now=NOW)
        assert replay["replayed"] is True
        assert replay["charge_id"] == first["charge_id"]
        assert replay["used_units"] == 4 and replay["remaining_units"] == 16
    assert count("ai_usage_charges", "org_id='org_a'") == 1
    assert rows("SELECT used_units FROM ai_usage_windows WHERE org_id='org_a' AND feature='summarize'")[0]["used_units"] == 4
    with pytest.raises(DuplicateError) as exc:
        entitlements.consume_ai(ctx["owner"], "summarize", units=5, idempotency_key="op-1", now=NOW)
    assert exc.value.code == "idempotency_conflict"
    with pytest.raises(DuplicateError) as exc:
        entitlements.consume_ai(ctx["owner"], "extract", units=4, idempotency_key="op-1", now=NOW)
    assert exc.value.code == "idempotency_conflict"
    assert ent_row("org_a")["ai_limits"]["summarize"] == 20


def test_ai_allowance_resets_in_new_period_window():
    ctx = active_org("org_a")  # term NOW..NOW+30d
    entitlements.consume_ai(ctx["owner"], "summarize", units=20, idempotency_key="dec-1", now=NOW)
    with pytest.raises(LimitExceededError):
        entitlements.consume_ai(ctx["owner"], "summarize", units=1, idempotency_key="dec-2", now=NOW)
    from datetime import datetime, timezone

    dec_start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    jan_start = datetime(2027, 1, 1, tzinfo=timezone.utc)
    dec = rows("SELECT * FROM ai_usage_windows WHERE org_id='org_a' AND feature='summarize'")[0]
    assert dec["period_start"] == dec_start and dec["period_end"] == jan_start
    # January 2027 falls inside the 30-day term (ends 2027-01-21) -> fresh window
    jan = datetime(2027, 1, 2, tzinfo=timezone.utc)
    r = entitlements.consume_ai(ctx["owner"], "summarize", units=1, idempotency_key="jan-1", now=jan)
    assert r["used_units"] == 1 and r["limit_units"] == 20 and r["remaining_units"] == 19
    assert r["period_start"] == jan_start
    assert count("ai_usage_windows", "org_id='org_a' AND feature='summarize'") == 2
    # December window unchanged
    assert rows("SELECT used_units FROM ai_usage_windows WHERE org_id='org_a' AND period_start=%s", (dec["period_start"],))[0]["used_units"] == 20
    # the same idempotency key from December still replays the December charge, not the January one
    replay = entitlements.consume_ai(ctx["owner"], "summarize", units=20, idempotency_key="dec-1", now=jan)
    assert replay["replayed"] is True and replay["used_units"] == 20


def test_ai_feature_not_in_plan_and_input_validation():
    ctx = active_org("org_a")
    with pytest.raises(AccessDeniedError) as exc:
        entitlements.consume_ai(ctx["owner"], "translate", units=1, idempotency_key="t-1", now=NOW)
    assert exc.value.code == "feature_not_entitled"
    with pytest.raises(ValidationError) as exc:
        entitlements.consume_ai(ctx["owner"], "summarize", units=0, idempotency_key="t-2", now=NOW)
    assert exc.value.code == "invalid_units"
    with pytest.raises(ValidationError) as exc:
        entitlements.consume_ai(ctx["owner"], "summarize", units=1001, idempotency_key="t-3", now=NOW)
    assert exc.value.code == "invalid_units"
    with pytest.raises(ValidationError) as exc:
        entitlements.consume_ai(ctx["owner"], "summarize", units=1, idempotency_key=None, now=NOW)
    assert exc.value.code == "invalid_idempotency_key"
    with pytest.raises(ValidationError) as exc:
        entitlements.consume_ai(ctx["owner"], "bad feature!", units=1, idempotency_key="t-4", now=NOW)
    assert exc.value.code == "invalid_feature"
    assert count("ai_usage_charges") == 0 and count("ai_usage_windows") == 0


# ---------------------------------------------------------------------------
# Restricted features / base vs extended entitlements
# ---------------------------------------------------------------------------

def test_restricted_feature_entitlement_base_vs_extended():
    a = active_org("org_a", "base_standard")
    b = active_org("org_b", "extended_pro")
    with pytest.raises(AccessDeniedError) as exc:
        entitlements.check_feature(a["owner"], "audit_export", now=NOW)
    assert exc.value.code == "feature_not_entitled"
    assert entitlements.check_feature(b["owner"], "audit_export", now=NOW)["allowed"] is True
    assert entitlements.check_feature(b["owner"], "api_access", now=NOW)["allowed"] is True
    with pytest.raises(AccessDeniedError) as exc:
        entitlements.check_feature(b["owner"], "sso", now=NOW)  # only extended_business
    assert exc.value.code == "feature_not_entitled"
    with pytest.raises(ValidationError) as exc:
        entitlements.check_feature(b["owner"], "bad feature!", now=NOW)
    assert exc.value.code == "invalid_feature"
    # feature flags are exposed on the entitlement snapshot
    assert entitlements.get_entitlements(a["owner"], now=NOW)["restricted_features"] == {}
    assert entitlements.get_entitlements(b["owner"], now=NOW)["restricted_features"]["audit_export"] is True
    # after expiry the feature is no longer available
    late = NOW + 31 * DAY
    db_expire_views = entitlements.get_entitlements(b["owner"], now=late)
    assert db_expire_views["active"] is False
    with pytest.raises(InvalidStateError) as exc:
        entitlements.check_feature(b["owner"], "audit_export", now=late)
    assert exc.value.code == "subscription_required"


def test_no_subscription_no_entitlement_and_cross_tenant_ops_do_not_leak():
    a = active_org("org_a", "base_standard")
    c = new_org("org_c")  # never purchased
    with pytest.raises(InvalidStateError) as exc:
        entitlements.add_member(c["owner"], "x", now=NOW)
    assert exc.value.code == "subscription_required"
    with pytest.raises(InvalidStateError):
        entitlements.upload_object(c["owner"], "docs/x.pdf", 1, now=NOW)
    with pytest.raises(InvalidStateError):
        entitlements.consume_ai(c["owner"], "summarize", idempotency_key="c-1", now=NOW)
    with pytest.raises(InvalidStateError):
        entitlements.check_feature(c["owner"], "audit_export", now=NOW)
    view = entitlements.get_entitlements(c["owner"], now=NOW)
    assert view["active"] is False and view["seats"] is None
    # org_c's actor cannot act on org_a's resources: the service always uses the actor's own org.
    with pytest.raises(InvalidStateError):
        entitlements.add_member(c["owner"], "emp-c", now=NOW)
    assert entitlements.get_entitlements(a["owner"], now=NOW)["seats"]["used"] == 0
    assert count("org_entitlements", "org_id='org_c'") == 0


def test_cross_tenant_consumption_is_isolated():
    a = active_org("org_a", "base_standard")  # seats 3, summarize 20, storage 500MB
    b = active_org("org_b", "base_plus")      # seats 8, summarize 60, storage 2GB
    entitlements.add_member(a["owner"], "a-emp", now=NOW)
    entitlements.add_member(a["owner"], "a-emp2", now=NOW)
    entitlements.add_member(a["owner"], "a-emp3", now=NOW)
    with pytest.raises(LimitExceededError):
        entitlements.add_member(a["owner"], "a-emp4", now=NOW)
    entitlements.upload_object(a["owner"], "a/file.pdf", 500 * MB, now=NOW)
    with pytest.raises(LimitExceededError):
        entitlements.upload_object(a["owner"], "a/one-more.pdf", 1, now=NOW)
    for i in range(20):
        entitlements.consume_ai(a["owner"], "summarize", units=1, idempotency_key=f"a-ai-{i}", now=NOW)
    with pytest.raises(LimitExceededError):
        entitlements.consume_ai(a["owner"], "summarize", units=1, idempotency_key="a-ai-over", now=NOW)

    # org_b is unaffected by org_a hitting every limit
    ent_b = ent_row("org_b")
    assert (ent_b["seats_used"], ent_b["storage_used_bytes"]) == (0, 0)
    assert count("ai_usage_windows", "org_id='org_b'") == 0
    entitlements.add_member(b["owner"], "b-emp", now=NOW)
    entitlements.upload_object(b["owner"], "b/file.pdf", 500 * MB, now=NOW)
    r = entitlements.consume_ai(b["owner"], "summarize", units=10, idempotency_key="b-ai-1", now=NOW)
    assert r["used_units"] == 10 and r["limit_units"] == 60
    # org_a usage is untouched by org_b activity
    ent_a = ent_row("org_a")
    assert (ent_a["seats_used"], ent_a["storage_used_bytes"]) == (3, 500 * MB)
    win_a = rows("SELECT used_units FROM ai_usage_windows WHERE org_id='org_a' AND feature='summarize'")[0]
    assert win_a["used_units"] == 20
    assert all(c["org_id"] == "org_b" for c in rows("SELECT org_id FROM ai_usage_charges WHERE idempotency_key='b-ai-1'"))
    # org_a cannot renew or upgrade org_b's subscription
    with pytest.raises(NotFoundError):
        payments.create_checkout(a["owner"], "base_plus", "upgrade", subscription_id=b["subscription_id"],
                                 idempotency_key="steal", now=NOW)


# ---------------------------------------------------------------------------
# Rollback after writes (fault injection seam) and invalid states
# ---------------------------------------------------------------------------

def test_seat_rollback_after_writes():
    ctx = active_org("org_a")
    for point in ("after_member_insert", "after_counter_update"):
        def boom(p, point=point):
            if p == point:
                raise InjectedFault(p)
        with pytest.raises(InjectedFault):
            entitlements.add_member(ctx["owner"], f"fault-{point}", now=NOW, _fault=boom)
        assert count("seat_members", "member_id=%s", (f"fault-{point}",)) == 0
        assert ent_row("org_a")["seats_used"] == 0
        assert count("audit_log", "action='member_added'") == 0
    # remove rollback restores the active seat
    entitlements.add_member(ctx["owner"], "emp-1", now=NOW)

    def boom_remove(p):
        if p == "after_member_removed":
            raise InjectedFault(p)
    with pytest.raises(InjectedFault):
        entitlements.remove_member(ctx["owner"], "emp-1", now=NOW, _fault=boom_remove)
    assert rows("SELECT status FROM seat_members WHERE member_id='emp-1'")[0]["status"] == "active"
    assert ent_row("org_a")["seats_used"] == 1


def test_storage_rollback_after_writes():
    ctx = active_org("org_a")
    for point in ("after_object_insert", "after_counter_update"):
        def boom(p, point=point):
            if p == point:
                raise InjectedFault(p)
        with pytest.raises(InjectedFault):
            entitlements.upload_object(ctx["owner"], f"docs/{point}.pdf", 100 * MB, now=NOW, _fault=boom)
        assert count("storage_objects", "object_key=%s", (f"docs/{point}.pdf",)) == 0
        assert ent_row("org_a")["storage_used_bytes"] == 0
    entitlements.upload_object(ctx["owner"], "docs/ok.pdf", 100 * MB, now=NOW)
    for point in ("after_object_update", "after_counter_update"):
        def boom_release(p, point=point):
            if p == point:
                raise InjectedFault(p)
        with pytest.raises(InjectedFault):
            entitlements.release_object(ctx["owner"], "docs/ok.pdf", now=NOW, _fault=boom_release)
        obj = rows("SELECT status FROM storage_objects WHERE object_key='docs/ok.pdf'")[0]
        assert obj["status"] == "active"
        assert ent_row("org_a")["storage_used_bytes"] == 100 * MB


def test_ai_rollback_after_writes():
    ctx = active_org("org_a")
    for point in ("after_counter_update", "after_charge_insert"):
        def boom(p, point=point):
            if p == point:
                raise InjectedFault(p)
        with pytest.raises(InjectedFault):
            entitlements.consume_ai(ctx["owner"], "summarize", units=5, idempotency_key=f"fault-{point}",
                                    now=NOW, _fault=boom)
        win = rows("SELECT used_units FROM ai_usage_windows WHERE org_id='org_a' AND feature='summarize'")
        assert win == [] or win[0]["used_units"] == 0
        assert count("ai_usage_charges", "org_id='org_a'") == 0
    # the same idempotency key succeeds after the failed transaction was rolled back
    r = entitlements.consume_ai(ctx["owner"], "summarize", units=5, idempotency_key="fault-after_charge_insert", now=NOW)
    assert r["replayed"] is False and r["used_units"] == 5
    assert ent_row("org_a")["seats_used"] == 0


def test_admin_limit_update_rollback():
    ctx = active_org("org_a")

    def boom(p):
        if p == "after_limit_update":
            raise InjectedFault(p)
    with pytest.raises(InjectedFault):
        entitlements.admin_set_limits(ctx["owner"], seat_limit=9, now=NOW, _fault=boom)
    assert ent_row("org_a")["seat_limit"] == plan("base_standard")["seat_limit"]
    assert count("audit_log", "action='admin_set_limits'") == 0


def test_check_constraints_are_enforced_by_database_as_backstop():
    from c03 import db
    from psycopg2 import errors as pg_errors

    ctx = active_org("org_a")

    def violate(cur):
        cur.execute("UPDATE org_entitlements SET seats_used = seat_limit + 1 WHERE org_id='org_a'")
    with pytest.raises(pg_errors.CheckViolation):
        db.run_tx(violate)

    def violate_storage(cur):
        cur.execute("UPDATE org_entitlements SET storage_used_bytes = storage_limit_bytes + 1 WHERE org_id='org_a'")
    with pytest.raises(pg_errors.CheckViolation):
        db.run_tx(violate_storage)

    def violate_ai(cur):
        cur.execute(
            "INSERT INTO ai_usage_windows (org_id, feature, period_start, period_end, limit_units, used_units) "
            "VALUES ('org_a','summarize','2026-12-01T00:00:00Z','2027-01-01T00:00:00Z', 20, 21)"
        )
    with pytest.raises(pg_errors.CheckViolation):
        db.run_tx(violate_ai)

    def violate_second_active(cur):
        cur.execute(
            "INSERT INTO subscriptions (org_id, plan_code, status, term_start, term_end, activated_by_payment_id) "
            "VALUES ('org_a','base_plus','active', now(), now() + interval '30 days', %s)",
            (ctx["payment_id"],),
        )
    with pytest.raises(pg_errors.UniqueViolation) as exc:
        db.run_tx(violate_second_active)
    assert exc.value.diag.constraint_name == "uq_subscriptions_one_active_per_org"
