"""Debt tracking and reminders (track-and-remind ONLY).

Explicit non-goals: no transfer, wallet, escrow or custody of funds exists in
this module or its schema. Proofs are synthetic placeholders matching
`synthetic:<token>`; no proof files or sensitive data are stored.

States:
  payment_pending --(debtor submits proof)--> pending_confirmation
  pending_confirmation --(creditor confirms)--> confirmed  (terminal; reminders stopped)
  pending_confirmation --(creditor rejects with reason)--> payment_pending (resubmission allowed)
  payment_pending/pending_confirmation --(creditor cancels)--> cancelled

Privacy: only the named creditor and debtor may read or act on a debt.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any

from . import db
from .common import (
    CREDITOR_ROLES,
    DEBTOR_ROLES,
    as_date,
    as_uuid,
    audit,
    get_actor,
    is_org_admin,
    now_utc,
    resolve_now,
    to_dict,
)
from .errors import AccessDeniedError, InvalidStateError, NotFoundError, ValidationError

PROOF_REF_RE = re.compile(r"^synthetic:[A-Za-z0-9_-]{1,64}$")
MAX_AMOUNT_MINOR = 10_000_000_000_000
REMINDER_OFFSETS = (("due_soon", -3), ("due_today", 0), ("overdue", 1))


def _actor_is_creditor_party(actor: dict) -> bool:
    return actor["role"] in CREDITOR_ROLES or (bool(actor["is_org_admin"]) and actor["role"] != "member")


def _actor_is_debtor_party(actor: dict) -> bool:
    return actor["role"] in DEBTOR_ROLES or (bool(actor["is_org_admin"]) and actor["role"] != "member")


def _debt_side(actor: dict, debt: dict) -> str | None:
    org = actor["org_id"]
    if org == debt["creditor_org_id"] and actor["id"] == debt["created_by"] and _actor_is_creditor_party(actor):
        return "creditor"
    if org == debt["debtor_org_id"] and actor["id"] == debt["debtor_actor_id"] and _actor_is_debtor_party(actor):
        return "debtor"
    return None


def _load_debt(cur, actor: dict, debt_id: Any, *, lock: bool = False) -> tuple[dict, str]:
    did = as_uuid(debt_id, "debt_id")
    cur.execute(
        "SELECT * FROM debts WHERE id=%s" + (" FOR UPDATE" if lock else ""),
        (did,),
    )
    debt = cur.fetchone()
    if debt is None:
        raise NotFoundError("debt not found", code="debt_not_found")
    debt = dict(debt)
    side = _debt_side(actor, debt)
    if side is None:
        # Conceal existence from unrelated orgs, same-org plain members and nonparty admins.
        raise NotFoundError("debt not found", code="debt_not_found")
    return debt, side


def _history(cur, debt_id, actor_id, actor_org_id, action, from_status, to_status, proof_id=None, reason=None, now=None):
    cur.execute(
        "INSERT INTO debt_history (debt_id, actor_id, actor_org_id, action, from_status, to_status, proof_id, reason, created_at) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (debt_id, actor_id, actor_org_id, action, from_status, to_status, proof_id, reason, resolve_now(now)),
    )


def _debt_detail(cur, debt: dict) -> dict:
    view = to_dict(debt)
    cur.execute("SELECT * FROM debt_proofs WHERE debt_id=%s ORDER BY submitted_at, id", (debt["id"],))
    view["proofs"] = [to_dict(r) for r in cur.fetchall()]
    cur.execute("SELECT * FROM debt_history WHERE debt_id=%s ORDER BY id", (debt["id"],))
    view["history"] = [to_dict(r) for r in cur.fetchall()]
    cur.execute(
        "SELECT id, kind, scheduled_for, status, stopped_at FROM debt_reminders WHERE debt_id=%s ORDER BY scheduled_for, id",
        (debt["id"],),
    )
    view["reminders"] = [to_dict(r) for r in cur.fetchall()]
    return view


# ---------------------------------------------------------------------------
# Create / read
# ---------------------------------------------------------------------------

def create_debt(
    actor_id: str,
    debtor_org_id: str,
    amount_minor: int,
    currency: str,
    description: str,
    due_date: date | str,
    *,
    debtor_actor_id: str | None = None,
    now: datetime | None = None,
) -> dict:
    now = resolve_now(now)
    if isinstance(amount_minor, bool) or not isinstance(amount_minor, int) or not (1 <= amount_minor <= MAX_AMOUNT_MINOR):
        raise ValidationError("amount_minor must be a positive integer", code="invalid_amount")
    if currency != "VND":
        raise ValidationError("only VND is supported", code="unsupported_currency")
    if not isinstance(description, str) or not description.strip() or len(description) > 500:
        raise ValidationError("description is required (1..500 chars)", code="invalid_description")
    due = as_date(due_date)
    if not isinstance(debtor_org_id, str) or not debtor_org_id:
        raise ValidationError("debtor_org_id is required", code="invalid_debtor")

    def op(cur):
        actor = get_actor(cur, actor_id)
        if not _actor_is_creditor_party(actor):
            raise AccessDeniedError(
                "only an authorized creditor organization actor may create a debt", code="creditor_role_required"
            )
        if debtor_org_id == actor["org_id"]:
            raise ValidationError("creditor and debtor organizations must differ", code="self_debt_not_allowed")
        cur.execute("SELECT 1 FROM app_orgs WHERE id=%s", (debtor_org_id,))
        if cur.fetchone() is None:
            raise ValidationError("debtor organization not found", code="debtor_not_found")
        if debtor_actor_id is None:
            cur.execute(
                "SELECT * FROM app_actors WHERE org_id=%s AND role='debtor_user' LIMIT 2",
                (debtor_org_id,),
            )
            candidates = cur.fetchall()
            if len(candidates) > 1:
                raise ValidationError("debtor_actor_id must identify one debtor", code="debtor_actor_required")
            debtor = candidates[0] if candidates else None
        else:
            cur.execute("SELECT * FROM app_actors WHERE org_id=%s AND id=%s", (debtor_org_id, debtor_actor_id))
            debtor = cur.fetchone()
        if debtor is None or not _actor_is_debtor_party(debtor):
            raise ValidationError(
                "debtor organization has no authorized debtor actor", code="debtor_not_authorized"
            )
        cur.execute(
            "INSERT INTO debts (creditor_org_id, debtor_org_id, created_by, debtor_actor_id, amount_minor, currency, "
            "description, due_date, status, created_at, updated_at) "
            "VALUES (%s,%s,%s,%s,%s,'VND',%s,%s,'payment_pending',%s,%s) RETURNING *",
            (actor["org_id"], debtor_org_id, actor_id, debtor["id"], amount_minor, description.strip(), due, now, now),
        )
        debt = dict(cur.fetchone())
        cur.execute(
            "INSERT INTO debt_parties (debt_id, org_id, side) VALUES (%s,%s,'creditor'), (%s,%s,'debtor')",
            (debt["id"], actor["org_id"], debt["id"], debtor_org_id),
        )
        for kind, offset in REMINDER_OFFSETS:
            cur.execute(
                "INSERT INTO debt_reminders (debt_id, kind, scheduled_for) VALUES (%s,%s,%s)",
                (debt["id"], kind, due + timedelta(days=offset)),
            )
        _history(cur, debt["id"], actor_id, actor["org_id"], "created", "none", "payment_pending", now=now)
        audit(cur, actor["org_id"], actor_id, "debt_created", "debt", debt["id"],
              {"debtor_org_id": debtor_org_id, "amount_minor": amount_minor})
        return _debt_detail(cur, debt)
    return db.run_tx(op)


def get_debt(actor_id: str, debt_id: str) -> dict:
    def op(cur):
        actor = get_actor(cur, actor_id)
        debt, side = _load_debt(cur, actor, debt_id)
        view = _debt_detail(cur, debt)
        view["viewer_side"] = side
        return view
    return db.run_tx(op)


def list_debts(actor_id: str) -> dict:
    """Payable (debtor org) and receivable (creditor org) lists (FR2-D10-03)."""
    def op(cur):
        actor = get_actor(cur, actor_id)
        org = actor["org_id"]
        receivable, payable = [], []
        if _actor_is_creditor_party(actor):
            cur.execute(
                "SELECT * FROM debts WHERE creditor_org_id=%s AND created_by=%s ORDER BY due_date, created_at, id",
                (org, actor_id),
            )
            receivable = [to_dict(r) for r in cur.fetchall()]
        if _actor_is_debtor_party(actor):
            cur.execute(
                "SELECT * FROM debts WHERE debtor_org_id=%s AND debtor_actor_id=%s ORDER BY due_date, created_at, id",
                (org, actor_id),
            )
            payable = [to_dict(r) for r in cur.fetchall()]
        return {"org_id": org, "receivable": receivable, "payable": payable}
    return db.run_tx(op)


# ---------------------------------------------------------------------------
# Proof submission / confirmation / rejection
# ---------------------------------------------------------------------------

def submit_proof(
    actor_id: str,
    debt_id: str,
    proof_ref: str,
    note: str = "",
    *,
    now: datetime | None = None,
) -> dict:
    now = resolve_now(now)
    if not isinstance(proof_ref, str) or not PROOF_REF_RE.match(proof_ref):
        raise ValidationError(
            "proof_ref must be a synthetic placeholder like 'synthetic:proof-001'", code="synthetic_proof_required"
        )
    if not isinstance(note, str) or len(note) > 500:
        raise ValidationError("note must be <= 500 chars", code="invalid_note")

    def op(cur):
        actor = get_actor(cur, actor_id)
        debt, side = _load_debt(cur, actor, debt_id, lock=True)
        if side != "debtor":
            raise AccessDeniedError("only the debtor organization may submit payment proof", code="debtor_only")
        if debt["status"] != "payment_pending":
            raise InvalidStateError(
                f"proof cannot be submitted while debt is {debt['status']}", code="invalid_debt_state"
            )
        cur.execute("SELECT 1 FROM debt_proofs WHERE debt_id=%s AND status='rejected' LIMIT 1", (debt["id"],))
        resubmission = cur.fetchone() is not None
        try:
            cur.execute(
                "INSERT INTO debt_proofs (debt_id, submitted_by, proof_ref, note, status, submitted_at) "
                "VALUES (%s,%s,%s,%s,'pending',%s) RETURNING *",
                (debt["id"], actor_id, proof_ref, note.strip(), now),
            )
        except db.psycopg2.errors.UniqueViolation as exc:
            raise InvalidStateError("a proof is already awaiting creditor decision", code="proof_already_pending") from exc
        proof = dict(cur.fetchone())
        cur.execute(
            "UPDATE debts SET status='pending_confirmation', updated_at=%s WHERE id=%s RETURNING *",
            (now, debt["id"]),
        )
        updated = dict(cur.fetchone())
        _history(
            cur, debt["id"], actor_id, actor["org_id"],
            "resubmitted" if resubmission else "proof_submitted",
            "payment_pending", "pending_confirmation", proof_id=proof["id"], now=now,
        )
        audit(cur, actor["org_id"], actor_id, "debt_proof_submitted", "debt", debt["id"],
              {"proof_id": str(proof["id"]), "resubmission": resubmission})
        view = _debt_detail(cur, updated)
        view["submitted_proof_id"] = str(proof["id"])
        view["resubmission"] = resubmission
        return view
    return db.run_tx(op)


def confirm_debt(actor_id: str, debt_id: str, *, now: datetime | None = None) -> dict:
    now = resolve_now(now)

    def op(cur):
        actor = get_actor(cur, actor_id)
        debt, side = _load_debt(cur, actor, debt_id, lock=True)
        if side != "creditor":
            raise AccessDeniedError("only the creditor organization may confirm a debt", code="creditor_only")
        if debt["status"] == "confirmed":
            raise InvalidStateError("debt already confirmed", code="already_confirmed")
        if debt["status"] != "pending_confirmation":
            raise InvalidStateError(
                f"debt cannot be confirmed while {debt['status']}: no pending proof", code="no_pending_proof"
            )
        cur.execute("SELECT * FROM debt_proofs WHERE debt_id=%s AND status='pending' FOR UPDATE", (debt["id"],))
        proof = cur.fetchone()
        if proof is None:
            raise InvalidStateError("no pending proof to confirm", code="no_pending_proof")
        cur.execute(
            "UPDATE debt_proofs SET status='accepted', decided_by=%s, decided_at=%s WHERE id=%s",
            (actor_id, now, proof["id"]),
        )
        cur.execute(
            "UPDATE debts SET status='confirmed', confirmed_at=%s, updated_at=%s WHERE id=%s RETURNING *",
            (now, now, debt["id"]),
        )
        updated = dict(cur.fetchone())
        cur.execute(
            "UPDATE debt_reminders SET status='stopped', stopped_at=%s WHERE debt_id=%s AND status='scheduled' RETURNING id",
            (now, debt["id"]),
        )
        stopped = len(cur.fetchall())
        _history(cur, debt["id"], actor_id, actor["org_id"], "confirmed",
                 "pending_confirmation", "confirmed", proof_id=proof["id"], now=now)
        audit(cur, actor["org_id"], actor_id, "debt_confirmed", "debt", debt["id"],
              {"proof_id": str(proof["id"]), "reminders_stopped": stopped})
        view = _debt_detail(cur, updated)
        view["reminders_stopped"] = stopped
        return view
    return db.run_tx(op)


def reject_debt(actor_id: str, debt_id: str, reason: str, *, now: datetime | None = None) -> dict:
    now = resolve_now(now)
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 500:
        raise ValidationError("a rejection reason is required (1..500 chars)", code="reason_required")

    def op(cur):
        actor = get_actor(cur, actor_id)
        debt, side = _load_debt(cur, actor, debt_id, lock=True)
        if side != "creditor":
            raise AccessDeniedError("only the creditor organization may reject a proof", code="creditor_only")
        if debt["status"] != "pending_confirmation":
            raise InvalidStateError(
                f"debt cannot be rejected while {debt['status']}", code="invalid_debt_state"
            )
        cur.execute("SELECT * FROM debt_proofs WHERE debt_id=%s AND status='pending' FOR UPDATE", (debt["id"],))
        proof = cur.fetchone()
        if proof is None:
            raise InvalidStateError("no pending proof to reject", code="no_pending_proof")
        clean_reason = reason.strip()
        cur.execute(
            "UPDATE debt_proofs SET status='rejected', decided_by=%s, decided_at=%s, decision_reason=%s WHERE id=%s",
            (actor_id, now, clean_reason, proof["id"]),
        )
        cur.execute(
            "UPDATE debts SET status='payment_pending', updated_at=%s WHERE id=%s RETURNING *",
            (now, debt["id"]),
        )
        updated = dict(cur.fetchone())
        _history(cur, debt["id"], actor_id, actor["org_id"], "rejected",
                 "pending_confirmation", "payment_pending", proof_id=proof["id"], reason=clean_reason, now=now)
        audit(cur, actor["org_id"], actor_id, "debt_rejected", "debt", debt["id"],
              {"proof_id": str(proof["id"]), "reason": clean_reason})
        return _debt_detail(cur, updated)
    return db.run_tx(op)


def cancel_debt(actor_id: str, debt_id: str, reason: str = "cancelled by creditor") -> dict:
    def op(cur):
        actor = get_actor(cur, actor_id)
        debt, side = _load_debt(cur, actor, debt_id, lock=True)
        if side != "creditor":
            raise AccessDeniedError("only the creditor organization may cancel a debt", code="creditor_only")
        if debt["status"] not in ("payment_pending", "pending_confirmation"):
            raise InvalidStateError(f"debt cannot be cancelled while {debt['status']}", code="invalid_debt_state")
        if debt["status"] == "pending_confirmation":
            raise InvalidStateError("a submitted proof must be confirmed or rejected", code="proof_awaiting_decision")
        cur.execute("UPDATE debts SET status='cancelled', updated_at=now() WHERE id=%s RETURNING *", (debt["id"],))
        updated = dict(cur.fetchone())
        cur.execute(
            "UPDATE debt_reminders SET status='stopped', stopped_at=now() WHERE debt_id=%s AND status='scheduled'",
            (debt["id"],),
        )
        _history(cur, debt["id"], actor_id, actor["org_id"], "cancelled", "payment_pending", "cancelled",
                 reason=reason[:500])
        return _debt_detail(cur, updated)
    return db.run_tx(op)


# ---------------------------------------------------------------------------
# C05 reminder substitute: scheduled reminder rows + due query
# ---------------------------------------------------------------------------

def due_reminders(
    today: date | str | None = None, *, now: datetime | None = None, actor_id: str | None = None
) -> list[dict]:
    """C05 substitute dispatcher query.

    Returns scheduled reminders due on/before `today` for non-terminal debts.
    A confirmed or cancelled debt has its reminders stopped and never appears.
    """
    if today is None:
        today = (resolve_now(now) if now else now_utc()).date()
    day = as_date(today, "today")

    def op(cur):
        actor = get_actor(cur, actor_id) if actor_id is not None else None
        cur.execute(
            "SELECT r.id, r.debt_id, r.kind, r.scheduled_for, r.status, d.status AS debt_status, "
            "d.creditor_org_id, d.debtor_org_id, d.created_by, d.debtor_actor_id, d.amount_minor, d.currency "
            "FROM debt_reminders r JOIN debts d ON d.id=r.debt_id "
            "WHERE r.status='scheduled' AND r.scheduled_for <= %s AND d.status NOT IN ('confirmed','cancelled') "
            "AND (%s IS NULL OR d.created_by=%s OR d.debtor_actor_id=%s) ORDER BY r.scheduled_for, r.id",
            (day, actor_id, actor_id, actor_id),
        )
        result = []
        for row in cur.fetchall():
            if actor is None or _debt_side(actor, row):
                result.append(to_dict({k: v for k, v in row.items() if k not in ("created_by", "debtor_actor_id")}))
        return result
    return db.run_tx(op)
