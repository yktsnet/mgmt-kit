"""Items of the definition (Ladder). Each cell of the 8 axes x 5 levels is split into items, kept per version.

The app holds the definition. parse_definition validates a definition received as rows.
"""

import re
import sqlite3
from dataclasses import dataclass

from .parse import AXES, AXIS_NAMES, SheetError, _table, _text
from .sources import Book

LEVELS = (1, 2, 3, 4, 5)
DEFINITION_HEADER = ["軸", "段階", "細目", "判定文", "Evidence"]
VERSION = re.compile(r"v(\d+)")


@dataclass(frozen=True)
class Item:
    axis: str
    level: int
    key: str
    text: str
    evidence: str

    @property
    def id(self) -> str:
        return f"{self.axis}-L{self.level}-{self.key}"


def parse_definition(book: Book) -> dict[int, list[Item]]:
    """Return items per version sheet (v1, v2, ...). Sheets not named vN are ignored."""
    out = {}
    for title, rows in book.items():
        m = VERSION.fullmatch(title.strip())
        if not m:
            continue
        out[int(m.group(1))] = _version(title, rows)
    if not out:
        raise SheetError("定義: no version sheet (v1, v2, ...)")
    return out


def _version(title: str, rows: list) -> list[Item]:
    items, seen = [], set()
    for i, r in enumerate(_table(rows), start=2):
        axis = _text(r.get("軸")).upper()
        level_text = _text(r.get("段階")).upper().removeprefix("L")
        key = _text(r.get("細目")).lower()
        text = _text(r.get("判定文"))
        if not text:
            continue
        where = f"定義 {title} row {i}"
        if axis not in AXES:
            raise SheetError(f"{where}: 軸 must be one of {'/'.join(AXES)}, got {axis!r}")
        if not level_text.isdigit() or int(level_text) not in LEVELS:
            raise SheetError(f"{where}: 段階 must be L1-L5, got {r.get('段階')!r}")
        if not re.fullmatch(r"[a-z]", key):
            raise SheetError(f"{where}: 細目 must be one letter a-z, got {key!r}")
        # Also read sheets created before the header was renamed to Evidence
        item = Item(axis, int(level_text), key, text, _text(r.get("Evidence", r.get("読むもの"))))
        if item.id in seen:
            raise SheetError(f"{where}: duplicate {item.id}")
        seen.add(item.id)
        items.append(item)
    missing = [f"{a}-L{lv}" for a in AXES for lv in LEVELS if not any(x.axis == a and x.level == lv for x in items)]
    if missing:
        raise SheetError(f"定義 {title}: cells without 細目: {', '.join(missing)}")
    return items


def latest_version(db: sqlite3.Connection) -> int | None:
    return db.execute("SELECT max(version) FROM definition_items").fetchone()[0]


# ---- Build the first version from ladder.md


def split_statement(text: str) -> list[str]:
    """Split a statement into items at each 。. Used only to build the first version; a person fixes the split later in Settings."""
    return [s.strip() + "。" for s in text.split("。") if s.strip()]


BY_NAME = {name: a for a, name in AXIS_NAMES.items()}


def from_ladder_md(text: str) -> list[Item]:
    items = []
    axis = None
    for line in text.splitlines():
        if line.startswith("## "):
            # Headings in the statement section are just the axis name, with no letter
            axis = BY_NAME.get(line[3:].strip())
            continue
        m = re.match(r"\|\s*L([1-5])\s*\|(.+?)\|(.+?)\|\s*$", line)
        if axis and m:
            # The people editing sheets do not write Markdown, so strip code marks
            level, statement, evidence = (int(m.group(1)), *(g.replace("`", "").strip() for g in m.group(2, 3)))
            for i, part in enumerate(split_statement(statement)):
                items.append(Item(axis, level, "abcdefghijklmnopqrstuvwxyz"[i], part, evidence))
    return items
