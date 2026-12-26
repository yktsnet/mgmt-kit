from pathlib import Path

import pytest

from app.parse import SheetError
from app.settings import seed
from app.store import connect
from app.workflow import act, add_memo, allowed, records, state_of

LADDER_MD = Path(__file__).resolve().parent.parent.parent / "ladder" / "docs" / "ladder.md"
P = "2026-H2"
GRACE = "grace-turner@example.com"  # Reviewer is emma-hughes


@pytest.fixture
def db():
    d = connect(":memory:")
    seed(d, LADDER_MD, demo=True)
    return d


def me(db, name):
    return db.execute("SELECT * FROM people WHERE email = ?", (f"{name}@example.com",)).fetchone()


# Guarantee: A Reviewer can Submit a review whose verdicts are complete.
# Guarantee: Only a Manager can Approve a Submitted review.
# Guarantee: A Manager can Reopen an Approved review, which returns it to Draft.
# Guarantee: Status changes are recorded with who made them, newest first.
def test_reviewer_submits_and_manager_approves(db):
    emma, alice = me(db, "emma-hughes"), me(db, "alice-walker")
    assert allowed(db, emma, GRACE, P, ready=True) == ["submit"]
    act(db, emma, GRACE, P, "submit", ready=True)
    assert state_of(db, GRACE, P)["state"] == "submitted"
    assert allowed(db, emma, GRACE, P, ready=True) == ["reopen"]
    assert allowed(db, alice, GRACE, P, ready=True) == ["approve", "reopen"]
    act(db, alice, GRACE, P, "approve", ready=True)
    # Only a Manager can revert Approved
    assert allowed(db, emma, GRACE, P, ready=True) == []
    act(db, alice, GRACE, P, "reopen", ready=True)
    assert state_of(db, GRACE, P)["state"] == "draft"
    assert [r["body"] for r in records(db, GRACE, P)] == ["Reopen", "Approve", "Submit"]


# Guarantee: A review with incomplete verdicts cannot be submitted, and the API returns 400.
def test_submit_needs_complete_verdicts(db):
    with pytest.raises(SheetError, match="途中"):
        act(db, me(db, "emma-hughes"), GRACE, P, "submit", ready=False)


# Guarantee: A person who is neither the Reviewer nor a Manager gets 403 when changing the review status.
def test_others_cannot_act(db):
    jack = me(db, "jack-foster")
    assert allowed(db, jack, GRACE, P, ready=True) == []
    with pytest.raises(SheetError, match="権限"):
        act(db, jack, GRACE, P, "submit", ready=True)


# Guarantee: Only a Manager can Approve a Submitted review.
def test_reviewer_cannot_approve(db):
    emma = me(db, "emma-hughes")
    act(db, emma, GRACE, P, "submit", ready=True)
    with pytest.raises(SheetError):
        act(db, emma, GRACE, P, "approve", ready=True)


# Guarantee: Memos are appended to the records.
# Guarantee: A memo of only whitespace is refused.
def test_memo_is_appended_and_empty_is_refused(db):
    emma = me(db, "emma-hughes")
    add_memo(db, emma, GRACE, P, "次は D を見る")
    with pytest.raises(SheetError):
        add_memo(db, emma, GRACE, P, "  ")
    (r,) = records(db, GRACE, P)
    assert (r["kind"], r["body"], r["by_name"]) == ("memo", "次は D を見る", "🐘 Emma Hughes")


# Guarantee: The record of a status change has a date and time.
# Guarantee: The record of a memo has a date and time.
def test_state_change_and_memo_are_recorded_with_time(db):
    import datetime as dt

    emma = me(db, "emma-hughes")
    act(db, emma, GRACE, P, "submit", ready=True)
    add_memo(db, emma, GRACE, P, "メモ")
    rs = records(db, GRACE, P)
    assert {r["kind"] for r in rs} == {"state", "memo"}
    for r in rs:
        assert dt.datetime.fromisoformat(r["at"])
