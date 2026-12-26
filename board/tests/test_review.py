import shutil
from pathlib import Path

import pytest

from app.definition import Item
from app.parse import SheetError
from app.review import AxisResult, axis_result, parse_review, person_level, results_for, template_rows
from app.sources.xlsx_folder import XlsxFolderSource
from app.settings import seed
from app.store import connect
from app.sync import sync

BOARD = Path(__file__).resolve().parent.parent
SAMPLES = BOARD / "samples" / "drive"

# Two items per level of A
ITEMS = [Item("A", lv, k, f"A{lv}{k}", "") for lv in range(1, 6) for k in "ab"]


def v(**kw):
    return {k.replace("_", "-"): val for k, val in kw.items()}


# Guarantee: An axis is L5 when every item from L2 to L5 passes.
def test_all_pass_reaches_l5():
    verdicts = {x.id: "○" for x in ITEMS if x.level >= 2}
    assert axis_result(ITEMS, verdicts, "A") == AxisResult(5, False)


# Guarantee: A failed item stops the axis one level below it, even when higher levels have blanks.
def test_fail_stops_below_even_with_blanks():
    verdicts = {"A-L2-a": "○", "A-L2-b": "○", "A-L3-a": "×"}
    assert axis_result(ITEMS, verdicts, "A") == AxisResult(2, False)


# Guarantee: An axis is undecided when it reaches a level that still has blank verdicts.
def test_blank_cell_is_pending():
    verdicts = {"A-L2-a": "○", "A-L2-b": "○", "A-L3-a": "○"}
    assert axis_result(ITEMS, verdicts, "A") == AxisResult(None, True)


# Guarantee: An axis is unobserved when L2 has an unobserved item.
def test_unobserved_at_l2_is_unobserved_axis():
    assert axis_result(ITEMS, {"A-L2-a": "未観測", "A-L2-b": "○"}, "A") == AxisResult(None, False)


# Guarantee: An unobserved item at L3 or above stops the axis one level below it.
def test_unobserved_above_l2_stops_there():
    verdicts = {"A-L2-a": "○", "A-L2-b": "○", "A-L3-a": "未観測", "A-L3-b": "○"}
    assert axis_result(ITEMS, verdicts, "A") == AxisResult(2, False)


# Guarantee: A failed item stops the axis one level below it, even when higher levels have blanks.
def test_fail_at_l2_is_l1():
    assert axis_result(ITEMS, {"A-L2-a": "×"}, "A") == AxisResult(1, False)


# Guarantee: A person's level is the lower of axes A and B.
# Guarantee: A person's level is undecided while either A or B is undecided.
def test_person_level_is_lower_of_a_and_b():
    r = {a: AxisResult(3, False) for a in "CDE"}
    assert person_level({**r, "A": AxisResult(4, False), "B": AxisResult(2, False)}) == 2
    assert person_level({**r, "A": AxisResult(4, False), "B": AxisResult(None, True)}) is None
    assert person_level({**r, "A": AxisResult(None, False), "B": AxisResult(2, False)}) is None


# Guarantee: The review sheet template lists only the items from L2 to L5.
def test_template_skips_l1():
    rows = template_rows(ITEMS)
    assert rows[0][4] == "判定"
    assert {r[1] for r in rows[1:]} == {"L2", "L3", "L4", "L5"}


def book(verdict="○"):
    return {
        "対象": [["メール", "X@example.com"], ["期", "2026-H2"], ["版", "v1"], ["Reviewer", "r@example.com"]],
        "評価": [["軸", "段階", "細目", "判定文", "判定", "根拠"], ["A", "L2", "a", "t", verdict, "見た"], ["A", "L2", "b", "t", "", ""]],
    }


# Guarantee: A verdict typed as o is read as a pass.
# Guarantee: Emails in a sheet are read in lower case.
# Guarantee: A sheet version written as v1 is accepted.
def test_parse_review_accepts_typed_variants():
    r = parse_review(book("o"))
    assert (r.email, r.version, r.reviewer) == ("x@example.com", 1, "r@example.com")
    assert r.verdicts == {"A-L2-a": ("○", "見た")}


# Guarantee: A verdict other than pass, fail or unobserved is an error.
def test_bad_verdict_is_an_error():
    with pytest.raises(SheetError, match="判定"):
        parse_review(book("たぶん"))


# Guarantee: The bundled samples load without errors as reviews of 7 people.
def test_samples_sync_into_levels(tmp_path):
    drive = tmp_path / "drive"
    shutil.copytree(SAMPLES, drive)
    db = connect(":memory:")
    seed(db, BOARD.parent / "ladder" / "docs" / "ladder.md", demo=True)
    assert sync(XlsxFolderSource(drive), db).errors == {}
    rows = {r["email"]: r["file_id"] for r in db.execute("SELECT email, file_id FROM reviews")}
    assert len(rows) == 7
    # ben-carter is A3 B1 C4 D3 E4 F2 G2 H3
    results, judged, total = results_for(db, rows["ben-carter@example.com"])
    assert {a: r.level for a, r in results.items()} == {"A": 3, "B": 1, "C": 4, "D": 3, "E": 4, "F": 2, "G": 2, "H": 3}
    assert person_level(results) == 1
    # henry-ward's F is unobserved
    results, _, _ = results_for(db, rows["henry-ward@example.com"])
    assert results["F"] == AxisResult(None, False)
    # daniel-brooks is pending except A and B
    results, judged, total = results_for(db, rows["daniel-brooks@example.com"])
    assert results["C"].pending and not results["A"].pending
    assert 0 < judged < total
