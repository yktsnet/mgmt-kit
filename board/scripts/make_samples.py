#!/usr/bin/env python3
"""Regenerate the board sheet templates and fictional dummy candidates and reviews. The app holds settings (members, openings, definition), so they are not generated here."""

import datetime as dt
import shutil
from pathlib import Path

import sys

from openpyxl import Workbook
from openpyxl.worksheet.datavalidation import DataValidation

BOARD = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BOARD))
LADDER_MD = BOARD.parent / "ladder" / "docs" / "ladder.md"
from app.demo import EVALUATORS  # noqa: E402
from app.parse import AXES  # noqa: E402
TEMPLATES = BOARD / "templates"
DRIVE = BOARD / "samples" / "drive"
DOMAIN = "example.com"

PROFILE_LABELS = ["氏名", "メール", "応募枠", "版", "応募日", "経路"]
INTERVIEWS_HEADER = ["回", "日付", "面接官", "所見"]
# The app holds hiring stages (CANDIDATE_STAGES in app/demo.py). Here the amount of interviews matches the stage.
# (name, opening, application date, source, [(interview date, interviewer, A-H, notes)]).
# A-H are the levels seen in the interview. None is an axis not asked, UNOBSERVED is one asked but with nothing to judge by
UNOBSERVED = "?"
CANDIDATES = [
    ("liam-price", "リード", "2026-03-02", "紹介", [
        ("2026-03-12", "alice-walker", [4, 3, None, 4, None, 3, None, None], "要件の詰め方が具体的"),
        ("2026-03-26", "emma-hughes", [None, 4, 2, None, 3, None, 3, 3], "型を自分で直した経験がある"),
    ]),
    ("mia-collins", "開発", "2026-02-16", "求人媒体", [
        ("2026-02-26", "daniel-brooks", [3, 3, None, 2, None, 2, None, 2], ""),
        ("2026-03-09", "alice-walker", [3, 3, 2, None, 3, 3, 2, None], "検証の設計を説明できる"),
    ]),
    ("noah-reed", "開発", "2026-03-20", "採用サイト", [
        ("2026-04-02", "grace-turner", [2, 3, None, 3, 3, 2, 3, 3], "基盤は強い。上流は未経験"),
    ]),
    ("olivia-hart", "開発", "2026-04-08", "求人媒体", []),
    ("ethan-shaw", "リード", "2026-04-15", "採用サイト", []),
    ("sophie-lane", "開発", "2026-02-02", "求人媒体", [
        ("2026-02-12", "daniel-brooks", [1, 2, UNOBSERVED, 1, UNOBSERVED, 1, 1, 2], "型に沿って書く経験が無い"),
    ]),
]


# Review levels of members. Names match the usage dummy roster so they can be joined with usage.
# Follows the "あるべき姿" and failure patterns in usage's README: people not following the workflows get a lower B. None is unobserved
STAFF = [
    ("alice-walker", [4, 4, 3, 4, 3, 4, 3, 3]),
    ("emma-hughes", [3, 4, 2, 3, 3, 3, 2, 3]),
    ("ben-carter", [3, 1, 4, 3, 4, 2, 2, 3]),
    ("henry-ward", [2, 2, 3, 2, None, None, 1, 2]),
    ("chloe-evans", [3, 2, 2, 2, 2, 2, None, None]),
    ("felix-grant", [2, 1, 3, 2, 2, 1, 1, 2]),
    ("daniel-brooks", [3, 3, 2, 3, 2, 2, 2, 2]),
    ("grace-turner", [2, 3, 1, 2, 2, 3, 3, 3]),
    ("isla-morgan", [2, 2, None, 1, 1, 2, 1, 1]),
    ("jack-foster", [1, 1, 2, 1, None, None, 1, 1]),
]


def items():
    from app.definition import from_ladder_md

    return from_ladder_md(LADDER_MD.read_text(encoding="utf-8"))


def judge(row: list, s, rationale: str) -> None:
    """Fill an item row with verdict and rationale from the level s seen on that axis."""
    level = int(row[1][1:])
    if s is None:
        return
    if s == UNOBSERVED:
        row[4] = "未観測" if level == 2 else None
    elif level <= s:
        row[4] = "○"
    elif level == s + 1:
        # In the cell not reached, mark only the first item ×. The level is decided without judging the rest
        row[4] = "×" if row[2] == "a" else None
    if row[4] in ("○", "×"):
        row[5] = rationale


def verdict_sheet(ws, scores: list | None, rationale: str = "PR と Issue を読んで確かめた") -> None:
    from app.review import template_rows

    by_axis = dict(zip(AXES, scores or [None] * len(AXES), strict=True))
    for row in template_rows(items()):
        if row[0] in AXES:
            judge(row, by_axis[row[0]], rationale)
        ws.append(row)
    dv = DataValidation(type="list", formula1='"○,×,未観測"', allow_blank=True)
    dv.add("E2:E500")
    ws.add_data_validation(dv)
    for col, width in zip("ABCDEF", (6, 6, 6, 64, 8, 36), strict=True):
        ws.column_dimensions[col].width = width


def candidate_book(profile: dict | None = None, interviews: list | None = None) -> Workbook:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "候補者"
    for i, label in enumerate(PROFILE_LABELS, start=1):
        ws.cell(row=i, column=1, value=label)
        value = profile[label] if profile else ("v1" if label == "版" else None)
        ws.cell(row=i, column=2, value=dt.date.fromisoformat(value) if label == "応募日" and value else value)
    ws.column_dimensions["A"].width = 10
    ws.column_dimensions["B"].width = 28

    iv = wb.create_sheet("面接")
    iv.append(INTERVIEWS_HEADER)
    for n, (date, who, _, note) in enumerate(interviews or [], start=1):
        iv.append([n, dt.date.fromisoformat(date), f"{who}@{DOMAIN}", note])
    iv.column_dimensions["C"].width = 26
    iv.column_dimensions["D"].width = 36
    # The template has an empty 面接1. From the second interview, duplicate the sheet as 面接2, 面接3, ...
    for n, (_, _, scores, _) in enumerate(interviews or [(None, None, None, None)], start=1):
        # Candidates do not bring their work, so verdicts come from what was heard (ladder/docs/hiring.md)
        verdict_sheet(wb.create_sheet(f"面接{n}"), scores, "担当した案件の話を聞いて確かめた")
    return wb


PERIOD_ID = "2026-H2"
# Dummy reviews, with verdicts built from STAFF scores. In-progress reviews have only A and B filled in; not-started people get no file
REVIEW_DONE = ["emma-hughes", "ben-carter", "chloe-evans", "grace-turner", "henry-ward"]
REVIEW_PARTIAL = ["daniel-brooks", "felix-grant"]


def review_book_template() -> Workbook:
    """Review template. Lists the items of the first Ladder version (v1), with the subject fields left blank."""
    wb = Workbook()
    meta = wb.active
    assert meta is not None
    meta.title = "対象"
    for label in ("メール", "期", "版", "Reviewer"):
        meta.append([label, "v1" if label == "版" else None])
    verdict_sheet(wb.create_sheet("評価"), None)
    return wb


def review_book(name: str, scores: list, partial: bool) -> Workbook:
    wb = Workbook()
    meta = wb.active
    assert meta is not None
    meta.title = "対象"
    ev = EVALUATORS.get(name)
    for row in (["メール", f"{name}@{DOMAIN}"], ["期", PERIOD_ID], ["版", "v1"], ["Reviewer", f"{ev}@{DOMAIN}" if ev else None]):
        meta.append(row)
    meta.column_dimensions["B"].width = 30
    # In-progress reviews have only A and B filled in. An unobserved axis gets L2 unobserved
    marked = [UNOBSERVED if v is None else v for v in scores]
    if partial:
        marked[2:] = [None] * (len(AXES) - 2)
    verdict_sheet(wb.create_sheet("評価"), marked)
    return wb


def main() -> None:
    for d in (TEMPLATES, DRIVE):
        shutil.rmtree(d, ignore_errors=True)
    (DRIVE / "candidates").mkdir(parents=True)
    TEMPLATES.mkdir(parents=True)

    candidate_book().save(TEMPLATES / "candidate.xlsx")
    review_book_template().save(TEMPLATES / "review.xlsx")
    (DRIVE / "reviews" / PERIOD_ID).mkdir(parents=True)
    staff = dict(STAFF)
    for name in REVIEW_DONE + REVIEW_PARTIAL:
        review_book(name, staff[name], name in REVIEW_PARTIAL).save(DRIVE / "reviews" / PERIOD_ID / f"{name}.xlsx")

    for name, req, applied, source, interviews in CANDIDATES:
        profile = {
            "氏名": name.replace("-", " ").title(),
            "メール": f"{name}@{DOMAIN}",
            "応募枠": req,
            "版": "v1",
            "応募日": applied,
            "経路": source,
        }
        candidate_book(profile, interviews).save(DRIVE / "candidates" / f"{name}.xlsx")
    print(f"wrote {len(CANDIDATES)} candidates and {len(REVIEW_DONE + REVIEW_PARTIAL)} reviews to {DRIVE.relative_to(BOARD)}")


if __name__ == "__main__":
    main()
