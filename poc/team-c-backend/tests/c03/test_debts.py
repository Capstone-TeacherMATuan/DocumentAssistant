"""Debt tracking: authorization, private synthetic proof, states, reminders, limits."""

from datetime import date, datetime, timedelta, timezone

import pytest

from c03 import db, debts
from c03.errors import AccessDeniedError, InvalidStateError, NotFoundError, ValidationError
from helpers import NOW, count, new_org, rows, seed_org

DAY = timedelta(days=1)
DUE = date(2027, 1, 15)
AFTER_DUE = date(2027, 2, 1)


def trio():
    c = new_org("org_cred")
    d = new_org("org_debt")
    o = new_org("org_other")
    return c, d, o


def make_debt(c, d, due=DUE, amount=250000, actor=None):
    return debts.create_debt(
        actor or c["creditor"], d["org_id"], amount, "VND", "Synthetic invoice #D-001", due, now=NOW
    )


def test_creditor_creates_debt_for_authorized_debtor_with_reminders_and_history():
    c, d, o = trio()
    debt = make_debt(c, d)
    assert debt["status"] == "payment_pending"
    assert debt["creditor_org_id"] == "org_cred" and debt["debtor_org_id"] == "org_debt"
    assert debt["amount_minor"] == 250000 and debt["currency"] == "VND"
    assert debt["description"] == "Synthetic invoice #D-001"
    assert str(debt["due_date"]) == "2027-01-15"
    assert debt["created_by"] == c["creditor"]
    assert debt["proofs"] == [] and debt["confirmed_at"] is None
    kinds = [(r["kind"], str(r["scheduled_for"]), r["status"]) for r in debt["reminders"]]
    assert kinds == [
        ("due_soon", "2027-01-12", "scheduled"),
        ("due_today", "2027-01-15", "scheduled"),
        ("overdue", "2027-01-16", "scheduled"),
    ]
    assert [(h["action"], h["from_status"], h["to_status"]) for h in debt["history"]] == [
        ("created", "none", "payment_pending")
    ]
    assert count("debt_parties", "debt_id=%s", (debt["id"],)) == 2
    # owner role may also create
    d2 = make_debt(c, d, actor=c["owner"])
    assert d2["status"] == "payment_pending"
    # date objects are accepted too
    d3 = debts.create_debt(c["finance"], d["org_id"], 1000, "VND", "Small synthetic debt", DUE, now=NOW)
    assert d3["amount_minor"] == 1000


def test_debt_creation_authorization_and_validation():
    c, d, o = trio()
    seed_org("org_plain", [("plain_member", "member", False)])
    with pytest.raises(AccessDeniedError) as exc:
        make_debt(c, d, actor=d["debtor"])  # debtor role cannot create as creditor
    assert exc.value.code == "creditor_role_required"
    with pytest.raises(AccessDeniedError) as exc:
        make_debt(c, d, actor=c["member"])  # same-org nonparty member
    assert exc.value.code == "creditor_role_required"
    with pytest.raises(ValidationError) as exc:
        debts.create_debt(c["creditor"], "org_plain", 1000, "VND", "x", DUE, now=NOW)
    assert exc.value.code == "debtor_not_authorized"
    with pytest.raises(ValidationError) as exc:
        debts.create_debt(c["creditor"], "org_cred", 1000, "VND", "x", DUE, now=NOW)
    assert exc.value.code == "self_debt_not_allowed"
    with pytest.raises(ValidationError) as exc:
        debts.create_debt(c["creditor"], "org_missing", 1000, "VND", "x", DUE, now=NOW)
    assert exc.value.code == "debtor_not_found"
    for bad_amount in (0, -5, True, 10_000_000_000_001):
        with pytest.raises(ValidationError) as exc:
            debts.create_debt(c["creditor"], d["org_id"], bad_amount, "VND", "x", DUE, now=NOW)
        assert exc.value.code == "invalid_amount"
    with pytest.raises(ValidationError) as exc:
        debts.create_debt(c["creditor"], d["org_id"], 1000, "USD", "x", DUE, now=NOW)
    assert exc.value.code == "unsupported_currency"
    with pytest.raises(ValidationError) as exc:
        debts.create_debt(c["creditor"], d["org_id"], 1000, "VND", "   ", DUE, now=NOW)
    assert exc.value.code == "invalid_description"
    with pytest.raises(ValidationError) as exc:
        debts.create_debt(c["creditor"], d["org_id"], 1000, "VND", "x", "not-a-date", now=NOW)
    assert exc.value.code == "invalid_date"
    assert count("debts") == 0 and count("debt_reminders") == 0


def test_only_the_two_parties_can_access_even_against_nonparty_admins():
    c, d, o = trio()
    debt = make_debt(c, d)
    did = debt["id"]
    # unrelated organization admin (is_org_admin = true) is concealed
    for actor in (o["admin"], o["owner"], o["member"], o["creditor"]):
        with pytest.raises(NotFoundError) as exc:
            debts.get_debt(actor, did)
        assert exc.value.code == "debt_not_found"
    # Roles alone do not make an actor a party, even in a party organization.
    nonparties = (c["member"], d["member"], c["finance"], c["admin"], d["owner"], d["admin"])
    for actor in nonparties:
        with pytest.raises(NotFoundError) as exc:
            debts.get_debt(actor, did)
        assert exc.value.code == "debt_not_found"
    # nonparties cannot mutate either and get the same concealed error
    for actor in (o["admin"], *nonparties):
        with pytest.raises(NotFoundError):
            debts.submit_proof(actor, did, "synthetic:proof-x", now=NOW)
        with pytest.raises(NotFoundError):
            debts.confirm_debt(actor, did, now=NOW)
        with pytest.raises(NotFoundError):
            debts.reject_debt(actor, did, "no", now=NOW)
        with pytest.raises(NotFoundError):
            debts.cancel_debt(actor, did)
    # lists: nonparties and same-org plain members see nothing
    for actor in (o["admin"], *nonparties):
        lst = debts.list_debts(actor)
        assert lst["receivable"] == [] and lst["payable"] == []
    # parties see it
    assert debts.get_debt(c["creditor"], did)["viewer_side"] == "creditor"
    assert debts.get_debt(d["debtor"], did)["viewer_side"] == "debtor"
    # unknown/invalid ids
    with pytest.raises(NotFoundError):
        debts.get_debt(c["creditor"], "00000000-0000-0000-0000-000000000000")
    with pytest.raises(ValidationError) as exc:
        debts.get_debt(c["creditor"], "not-a-uuid")
    assert exc.value.code == "invalid_id"


def test_payable_and_receivable_lists():
    c, d, o = trio()
    debt = make_debt(c, d)
    other_debt = make_debt(o, d, amount=5000, due=date(2027, 2, 1))
    rec_c = debts.list_debts(c["creditor"])
    assert [x["id"] for x in rec_c["receivable"]] == [debt["id"]] and rec_c["payable"] == []
    pay_d = debts.list_debts(d["debtor"])
    assert pay_d["receivable"] == []
    assert {x["id"] for x in pay_d["payable"]} == {debt["id"], other_debt["id"]}
    both = debts.list_debts(d["owner"])
    assert both["payable"] == []
    assert both["receivable"] == []


def test_debtor_submits_synthetic_proof_then_creditor_confirms_and_reminders_stop():
    c, d, o = trio()
    debt = make_debt(c, d, due=date(2027, 1, 15))
    did = debt["id"]
    submitted = debts.submit_proof(d["debtor"], did, "synthetic:proof-001", "synthetic bank slip placeholder", now=NOW)
    assert submitted["status"] == "pending_confirmation"
    proof = submitted["proofs"][0]
    assert proof["status"] == "pending" and proof["proof_ref"] == "synthetic:proof-001"
    assert proof["submitted_by"] == d["debtor"] and proof["decided_at"] is None
    assert submitted["submitted_proof_id"] == str(proof["id"]) and submitted["resubmission"] is False
    assert submitted["history"][-1]["action"] == "proof_submitted"
    # reminders still scheduled while awaiting confirmation, and visible as due after due date
    due_before = debts.due_reminders(today=AFTER_DUE)
    assert {r["debt_id"] for r in due_before} >= {debt["id"]}

    confirmed = debts.confirm_debt(c["creditor"], did, now=NOW + DAY)
    assert confirmed["status"] == "confirmed" and confirmed["confirmed_at"] == NOW + DAY
    assert confirmed["reminders_stopped"] == 3
    assert all(r["status"] == "stopped" and r["stopped_at"] == NOW + DAY for r in confirmed["reminders"])
    accepted = confirmed["proofs"][0]
    assert accepted["status"] == "accepted" and accepted["decided_by"] == c["creditor"]
    assert accepted["decided_at"] == NOW + DAY
    assert confirmed["history"][-1]["action"] == "confirmed"
    # confirmation stops all reminders even far past the due date
    assert debts.due_reminders(today=AFTER_DUE) == []
    assert debts.due_reminders(today=date(2027, 1, 12)) == []
    sent = rows("SELECT status, stopped_at FROM debt_reminders WHERE debt_id=%s ORDER BY scheduled_for", (did,))
    assert all(r["status"] == "stopped" and r["stopped_at"] is not None for r in sent)

    # invalid follow-ups after confirmation
    with pytest.raises(InvalidStateError) as exc:
        debts.confirm_debt(c["creditor"], did, now=NOW + 2 * DAY)
    assert exc.value.code == "already_confirmed"
    with pytest.raises(InvalidStateError) as exc:
        debts.reject_debt(c["creditor"], did, "too late", now=NOW + 2 * DAY)
    assert exc.value.code == "invalid_debt_state"
    with pytest.raises(InvalidStateError) as exc:
        debts.submit_proof(d["debtor"], did, "synthetic:proof-002", now=NOW + 2 * DAY)
    assert exc.value.code == "invalid_debt_state"
    with pytest.raises(InvalidStateError) as exc:
        debts.cancel_debt(c["creditor"], did)
    assert exc.value.code == "invalid_debt_state"
    # both parties still see full proof/state history
    for actor in (c["creditor"], d["debtor"]):
        view = debts.get_debt(actor, did)
        assert [p["proof_ref"] for p in view["proofs"]] == ["synthetic:proof-001"]
        assert [h["action"] for h in view["history"]] == ["created", "proof_submitted", "confirmed"]


def test_proof_validation_and_role_checks():
    c, d, o = trio()
    debt = make_debt(c, d)
    did = debt["id"]
    for bad in ("invoice.pdf", "synthetic:", "synthetic:bad space", "synthetic:" + "a" * 65, "", None, 123):
        with pytest.raises(ValidationError) as exc:
            debts.submit_proof(d["debtor"], did, bad, now=NOW)
        assert exc.value.code == "synthetic_proof_required"
    with pytest.raises(ValidationError) as exc:
        debts.submit_proof(d["debtor"], did, "synthetic:ok", "n" * 600, now=NOW)
    assert exc.value.code == "invalid_note"
    # creditor side cannot submit proof
    with pytest.raises(AccessDeniedError) as exc:
        debts.submit_proof(c["creditor"], did, "synthetic:proof-001", now=NOW)
    assert exc.value.code == "debtor_only"
    with pytest.raises(AccessDeniedError) as exc:
        debts.submit_proof(c["creditor"], did, "synthetic:proof-001", now=NOW)
    assert exc.value.code == "debtor_only"
    # debtor side cannot confirm or reject
    debts.submit_proof(d["debtor"], did, "synthetic:proof-001", now=NOW)
    with pytest.raises(AccessDeniedError) as exc:
        debts.confirm_debt(d["debtor"], did, now=NOW)
    assert exc.value.code == "creditor_only"
    with pytest.raises(AccessDeniedError) as exc:
        debts.reject_debt(d["debtor"], did, "no", now=NOW)
    assert exc.value.code == "creditor_only"
    with pytest.raises(AccessDeniedError) as exc:
        debts.cancel_debt(d["debtor"], did)
    assert exc.value.code == "creditor_only"
    # The named creditor confirms the proof.
    out = debts.confirm_debt(c["creditor"], did, now=NOW)
    assert out["status"] == "confirmed"
    # a second proof while one is pending is an invalid state
    debt2 = make_debt(c, d, amount=1000)
    debts.submit_proof(d["debtor"], debt2["id"], "synthetic:proof-010", now=NOW)
    with pytest.raises(InvalidStateError) as exc:
        debts.submit_proof(d["debtor"], debt2["id"], "synthetic:proof-011", now=NOW)
    assert exc.value.code == "invalid_debt_state"
    assert count("debt_proofs", "debt_id=%s", (debt2["id"],)) == 1


def test_reject_with_reason_returns_to_payment_pending_and_allows_resubmission():
    c, d, o = trio()
    debt = make_debt(c, d)
    did = debt["id"]
    # cannot confirm or reject before any proof exists
    with pytest.raises(InvalidStateError) as exc:
        debts.confirm_debt(c["creditor"], did, now=NOW)
    assert exc.value.code == "no_pending_proof"
    with pytest.raises(InvalidStateError) as exc:
        debts.reject_debt(c["creditor"], did, "no proof", now=NOW)
    assert exc.value.code == "invalid_debt_state"

    debts.submit_proof(d["debtor"], did, "synthetic:proof-001", now=NOW)
    # rejection requires a non-empty reason
    for bad in ("", "   ", None, "r" * 501):
        with pytest.raises(ValidationError) as exc:
            debts.reject_debt(c["creditor"], did, bad, now=NOW)
        assert exc.value.code == "reason_required"
    rejected = debts.reject_debt(c["creditor"], did, "Amount on synthetic slip does not match", now=NOW + DAY)
    assert rejected["status"] == "payment_pending" and rejected["confirmed_at"] is None
    p1 = rejected["proofs"][0]
    assert p1["status"] == "rejected" and p1["decision_reason"] == "Amount on synthetic slip does not match"
    assert p1["decided_by"] == c["creditor"] and p1["decided_at"] == NOW + DAY
    # reminders remain scheduled after rejection (money not confirmed)
    assert all(r["status"] == "scheduled" for r in rejected["reminders"])
    assert {r["debt_id"] for r in debts.due_reminders(today=AFTER_DUE)} == {did}
    assert rejected["history"][-1]["action"] == "rejected"
    assert rejected["history"][-1]["reason"] == "Amount on synthetic slip does not match"
    # confirming after rejection is invalid until resubmission
    with pytest.raises(InvalidStateError):
        debts.confirm_debt(c["creditor"], did, now=NOW + 2 * DAY)

    resub = debts.submit_proof(d["debtor"], did, "synthetic:proof-002", "corrected synthetic slip", now=NOW + 2 * DAY)
    assert resub["status"] == "pending_confirmation" and resub["resubmission"] is True
    assert [p["status"] for p in resub["proofs"]] == ["rejected", "pending"]
    assert [p["proof_ref"] for p in resub["proofs"]] == ["synthetic:proof-001", "synthetic:proof-002"]
    assert resub["history"][-1]["action"] == "resubmitted"

    final = debts.confirm_debt(c["creditor"], did, now=NOW + 3 * DAY)
    assert final["status"] == "confirmed"
    assert [p["status"] for p in final["proofs"]] == ["rejected", "accepted"]
    assert [h["action"] for h in final["history"]] == [
        "created", "proof_submitted", "rejected", "resubmitted", "confirmed",
    ]
    assert all(r["status"] == "stopped" for r in final["reminders"])
    assert debts.due_reminders(today=AFTER_DUE) == []
    # repeated rejection of the same proof is impossible
    with pytest.raises(InvalidStateError):
        debts.reject_debt(c["creditor"], did, "again", now=NOW + 4 * DAY)


def test_cancel_rules_and_reminders():
    c, d, o = trio()
    debt = make_debt(c, d)
    debts.submit_proof(d["debtor"], debt["id"], "synthetic:proof-001", now=NOW)
    with pytest.raises(InvalidStateError) as exc:
        debts.cancel_debt(c["creditor"], debt["id"])
    assert exc.value.code == "proof_awaiting_decision"
    debts.reject_debt(c["creditor"], debt["id"], "wrong synthetic slip", now=NOW)
    cancelled = debts.cancel_debt(c["creditor"], debt["id"], "no longer relevant")
    assert cancelled["status"] == "cancelled"
    assert all(r["status"] == "stopped" for r in cancelled["reminders"])
    assert debts.due_reminders(today=AFTER_DUE) == []
    with pytest.raises(InvalidStateError):
        debts.submit_proof(d["debtor"], debt["id"], "synthetic:proof-002", now=NOW)
    with pytest.raises(InvalidStateError):
        debts.confirm_debt(c["creditor"], debt["id"], now=NOW)
    # cancel on a fresh payment_pending debt
    debt2 = make_debt(c, d, amount=999)
    out = debts.cancel_debt(c["creditor"], debt2["id"])
    assert out["status"] == "cancelled"
    assert debts.due_reminders(today=AFTER_DUE) == []


def test_due_reminders_schedule_visibility():
    c, d, o = trio()
    debt = make_debt(c, d, due=date(2027, 1, 15))
    assert debts.due_reminders(today=date(2027, 1, 11)) == []
    r = debts.due_reminders(today=date(2027, 1, 12))
    assert [(x["kind"], str(x["scheduled_for"])) for x in r] == [("due_soon", "2027-01-12")]
    r = debts.due_reminders(today=date(2027, 1, 15))
    assert [x["kind"] for x in r] == ["due_soon", "due_today"]
    r = debts.due_reminders(today=date(2027, 1, 16))
    assert [x["kind"] for x in r] == ["due_soon", "due_today", "overdue"]
    # string dates and datetime `now` are accepted
    assert len(debts.due_reminders(today="2027-01-16")) == 3
    assert len(debts.due_reminders(now=datetime(2027, 1, 16, tzinfo=timezone.utc))) == 3


def test_debt_module_has_no_transfer_wallet_escrow_or_custody():
    forbidden_words = ("wallet", "escrow", "custody", "balance", "transfer", "payout", "ledger_account")
    tables = rows("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
    for t in tables:
        for word in forbidden_words:
            assert word not in t["table_name"], f"forbidden custody-like table {t['table_name']}"
    for fn in ("transfer", "pay", "deposit", "withdraw", "hold_funds", "release_funds", "top_up"):
        assert not hasattr(debts, fn), f"forbidden custody-like function {fn}"
    # proof storage is metadata only: no binary columns in debt tables
    cols = rows(
        "SELECT table_name, column_name, data_type FROM information_schema.columns "
        "WHERE table_schema='public' AND table_name IN ('debt_proofs','debt_history','debt_reminders','debts')"
    )
    assert all(c["data_type"] != "bytea" for c in cols)
    assert {c["column_name"] for c in cols if c["table_name"] == "debt_proofs"} >= {"proof_ref", "status", "submitted_by"}
    # a confirmed debt does not move or hold money: only revenue_entries exist, and only for subscription payments
    c, d, o = trio()
    debt = make_debt(c, d)
    debts.submit_proof(d["debtor"], debt["id"], "synthetic:proof-001", now=NOW)
    debts.confirm_debt(c["creditor"], debt["id"], now=NOW)
    assert count("revenue_entries") == 0
    assert count("debts", "status='confirmed'") == 1
