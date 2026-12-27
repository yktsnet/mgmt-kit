"""Who can see what. Lists, person pages, the Now tab and the API all filter by these rules.

- A Manager can see everything
- A Member can see only the reviews and records of the people they are Reviewer for, and their own review once it is Approved
- Hiring (candidates, interview notes) is visible to people granted Hiring in Settings and to Managers
- Only a Manager can see and edit Settings
- A tab is shown only to people who have something to see in it. A Member with no hiring and no reviewees gets only the Now tab
"""

import sqlite3

from .workflow import APPROVED, state_of


def is_manager(me: sqlite3.Row | None) -> bool:
    return me is not None and me["role"] == "manager"


def reviews_of(db: sqlite3.Connection, me: sqlite3.Row, email: str) -> bool:
    """Whether me is email's Reviewer."""
    return db.execute("SELECT 1 FROM people WHERE email = ? AND evaluator = ?", (email, me["email"])).fetchone() is not None


def is_reviewer(db: sqlite3.Connection, me: sqlite3.Row | None) -> bool:
    """Whether me is anyone's Reviewer."""
    return me is not None and db.execute("SELECT 1 FROM people WHERE evaluator = ?", (me["email"],)).fetchone() is not None


def can_see_review(db: sqlite3.Connection, me: sqlite3.Row | None, email: str, period: str | None) -> bool:
    if me is None:
        return False
    if is_manager(me) or reviews_of(db, me, email):
        return True
    if email != me["email"] or not period:
        return False
    st = state_of(db, email, period)
    return st is not None and st["state"] == APPROVED


def has_reviews(db: sqlite3.Connection, me: sqlite3.Row | None) -> bool:
    """Whether to show the reviews tab. Hidden from people with no visible review."""
    if me is None:
        return False
    if is_manager(me) or is_reviewer(db, me):
        return True
    return db.execute("SELECT 1 FROM review_states WHERE email = ? AND state = ?", (me["email"], APPROVED)).fetchone() is not None


def can_see_records(db: sqlite3.Connection, me: sqlite3.Row | None, email: str) -> bool:
    """The review record (memos and state changes). Never shown to the reviewee, even once Approved."""
    return me is not None and (is_manager(me) or reviews_of(db, me, email))


def can_see_person(db: sqlite3.Connection, me: sqlite3.Row | None, email: str) -> bool:
    """Whether to show the person's row on the Now tab. Own row is shown for usage; the review is filtered separately by can_see_review."""
    return me is not None and (is_manager(me) or email == me["email"] or reviews_of(db, me, email))


def can_hire(me: sqlite3.Row | None) -> bool:
    return me is not None and (is_manager(me) or bool(me["hiring"]))
