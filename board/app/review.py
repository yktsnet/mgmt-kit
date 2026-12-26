"""Read review sheets and derive axis levels and the person's level from per-item verdicts.

The format is defined in "評価" of docs/sheets.md, and how levels are decided in ladder/docs/ladder.md.
"""

import sqlite3
from dataclasses import dataclass, field

from .definition import Item
from .parse import AXES, SheetError, _sheet, _table, _text
from .sources import Book

PASS, FAIL, UNOBSERVED = "○", "×", "未観測"
VERDICTS = (PASS, FAIL, UNOBSERVED)
# Accept variations in hand-typed marks
ALIASES = {"o": PASS, "○": PASS, "〇": PASS, "x": FAIL, "×": FAIL, "✕": FAIL, "未観測": UNOBSERVED, "-": UNOBSERVED}
REVIEW_HEADER = ["軸", "段階", "細目", "判定文", "判定", "根拠"]
# L1 is the floor and describes what someone cannot do, so it gets no verdict
JUDGED_LEVELS = (2, 3, 4, 5)


@dataclass
class Review:
    email: str
    period: str
    version: int
    reviewer: str
    # "A-L3-a" → (verdict, rationale). Blank verdicts are omitted
    verdicts: dict[str, tuple[str, str]] = field(default_factory=dict)


def parse_review(book: Book) -> Review:
    meta = {}
    for row in _sheet(book, "対象"):
        if row and _text(row[0]):
            meta[_text(row[0])] = row[1] if len(row) > 1 else None
    email = _text(meta.get("メール")).lower()
    if not email:
        raise SheetError("対象: メール is empty")
    try:
        version = parse_version(meta.get("版"))
    except SheetError as e:
        raise SheetError(f"対象: {e}") from None
    review = Review(email, _text(meta.get("期")), version, _text(meta.get("Reviewer")).lower())
    review.verdicts = parse_verdicts(_sheet(book, "評価"), "評価")
    return review


def parse_version(value) -> int:
    text = _text(value).lower().removeprefix("v")
    if not text.isdigit():
        raise SheetError(f"版 must be v1, v2, ..., got {value!r}")
    return int(text)


def parse_verdicts(rows: list, sheet: str) -> dict[str, tuple[str, str]]:
    """From a table with one item per row, return only items with a verdict. Review and interview sheets share this format."""
    out = {}
    for i, r in enumerate(_table(rows), start=2):
        raw = _text(r.get("判定"))
        if not raw:
            continue
        verdict = ALIASES.get(raw.lower())
        if not verdict:
            raise SheetError(f"{sheet} row {i}: 判定 must be ○, × or 未観測, got {raw!r}")
        item_id = f"{_text(r.get('軸')).upper()}-L{_text(r.get('段階')).upper().removeprefix('L')}-{_text(r.get('細目')).lower()}"
        out[item_id] = (verdict, _text(r.get("根拠")))
    return out


@dataclass
class AxisResult:
    # Level. None if unobserved
    level: int | None
    # Blank verdicts remain and the level is not yet decided
    pending: bool


def axis_result(items: list[Item], verdicts: dict[str, str], axis: str) -> AxisResult:
    """Starting at L2, move up while every item in the cell is ○. An × stops below that cell.

    If a cell has both × and blanks, stop at the × (the level is decided without judging higher cells).
    If L2 has an unobserved item, the axis is unobserved.
    """
    level = 1
    for lv in JUDGED_LEVELS:
        cell = [verdicts.get(x.id) for x in items if x.axis == axis and x.level == lv]
        if not cell:
            continue
        if FAIL in cell:
            return AxisResult(level, False)
        if None in cell:
            return AxisResult(None, True)
        if UNOBSERVED in cell:
            return AxisResult(None if lv == 2 else level, False)
        level = lv
    return AxisResult(level, False)


def person_level(results: dict[str, AxisResult]) -> int | None:
    """The person's level is the lower of A and B. Undecided if either is unobserved or pending."""
    a, b = results["A"], results["B"]
    if a.pending or b.pending or a.level is None or b.level is None:
        return None
    return min(a.level, b.level)


def template_rows(items: list[Item]) -> list[list]:
    """Contents of the review sheet's "評価". Only L2-L5 items are judged."""
    rows = [REVIEW_HEADER]
    for x in sorted(items, key=lambda x: (x.axis, x.level, x.key)):
        if x.level in JUDGED_LEVELS:
            rows.append([x.axis, f"L{x.level}", x.key, x.text, None, None])
    return rows


def store_review(db: sqlite3.Connection, file_id: str, review: Review) -> None:
    db.execute("DELETE FROM reviews WHERE file_id = ?", (file_id,))
    db.execute(
        "INSERT INTO reviews (file_id, email, period, version, reviewer) VALUES (?, ?, ?, ?, ?)",
        (file_id, review.email, review.period, review.version, review.reviewer or None),
    )
    db.executemany(
        "INSERT INTO verdicts (file_id, item, verdict, note) VALUES (?, ?, ?, ?)",
        [(file_id, item, v, note) for item, (v, note) in review.verdicts.items()],
    )


def results_for(db: sqlite3.Connection, file_id: str) -> tuple[dict[str, AxisResult], int, int]:
    """Per-axis results of one review, with the number of items judged and to be judged."""
    r = db.execute("SELECT version FROM reviews WHERE file_id = ?", (file_id,)).fetchone()
    verdicts = dict(db.execute("SELECT item, verdict FROM verdicts WHERE file_id = ?", (file_id,)).fetchall())
    return results_of(db, r["version"], verdicts)


def results_of(db: sqlite3.Connection, version: int, verdicts: dict[str, str]) -> tuple[dict[str, AxisResult], int, int]:
    rows = db.execute("SELECT * FROM definition_items WHERE version = ?", (version,)).fetchall()
    if not rows:
        raise SheetError(f"definition v{version} not found")
    items = [Item(x["axis"], x["level"], x["key"], x["text"], x["evidence"]) for x in rows]
    judged_ids = {x.id for x in items if x.level in JUDGED_LEVELS}
    return {a: axis_result(items, verdicts, a) for a in AXES}, len(judged_ids & verdicts.keys()), len(judged_ids)
