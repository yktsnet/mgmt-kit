import html as htmllib
import json
import re
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config
from app.definition import from_ladder_md
from app.main import create_app

BOARD = Path(__file__).resolve().parent.parent
# The number of items depends on the 。 in ladder.md statements, so count instead of hardcoding. L1 is not judged, so it is not shown
N_ITEMS = sum(x.level > 1 for x in from_ladder_md((BOARD.parent / "ladder" / "docs" / "ladder.md").read_text(encoding="utf-8")))


@pytest.fixture
def client(tmp_path, monkeypatch):
    drive = tmp_path / "drive"
    shutil.copytree(BOARD / "samples" / "drive", drive)
    monkeypatch.setenv("BOARD_XLSX_DIR", str(drive))
    monkeypatch.setenv("BOARD_SYNC_INTERVAL", "0")
    monkeypatch.setenv("BOARD_DB", ":memory:")
    c = TestClient(create_app(config.load()))
    c.post("/auth/demo", data={"email": "alice-walker@example.com"})
    return c


# Guarantee: The top page sends a person who can see reviews to the review list.
def test_home_goes_to_reviews(client):
    assert client.get("/", follow_redirects=False).headers["location"] == "/reviews"


# Guarantee: The review list is grouped by Reviewer.
# Guarantee: The review list shows each Reviewer's number of people, Submitted reviews and Approved reviews.
def test_reviews_grouped_by_reviewer_with_status(client):
    html = client.get("/reviews").text
    assert "3 members · 0 submitted · 0 approved" in html
    assert "Reviewer 未割り当て" in html
    for s in ("Not started", "In progress", "Ready"):
        assert s in html
    assert 'href="/reviews/2026-H2/ben-carter@example.com"' in html


# Guarantee: A person's review page shows the Reviewer, the person's level, and the verdict and grounds of each item.
def test_review_detail_shows_levels_and_verdicts(client):
    html = client.get("/reviews/2026-H2/ben-carter@example.com").text
    assert "Reviewer 🐊 Alice Walker" in html
    assert '<span class="big">L1</span>' in html
    assert "item verdict fail" in html and "PR と Issue を読んで確かめた" in html


# Guarantee: The review page of a person without a sheet says that there is no sheet yet.
# Guarantee: The review page of someone who is not on the staff returns 404.
def test_not_started_has_no_sheet(client):
    html = client.get("/reviews/2026-H2/jack-foster@example.com").text
    assert "評価のシートがまだ無い" in html
    assert client.get("/reviews/2026-H2/nobody@example.com").status_code == 404


# Guarantee: A submitted review appears as Submitted in the review list.
# Guarantee: Memos appear in the records on the review page.
def test_submit_and_memo_show_in_record(client):
    base = "/api/reviews/2026-H2/grace-turner@example.com"
    assert client.post(base + "/memo", json={"body": "次は D を見る"}).status_code == 200
    assert client.post(base + "/action", json={"action": "submit"}).status_code == 200
    html = client.get("/reviews/2026-H2/grace-turner@example.com").text
    assert "次は D を見る" in html and 'data-review-action="approve"' in html
    assert "Submitted" in client.get("/reviews").text


# Guarantee: A review with incomplete verdicts cannot be submitted, and the API returns 400.
def test_submit_refused_while_in_progress(client):
    r = client.post("/api/reviews/2026-H2/felix-grant@example.com/action", json={"action": "submit"})
    assert r.status_code == 400


# ---- Page contents

USAGE = BOARD.parent / "usage" / "tools" / "usage" / "claude-code"


def readme_skills(name: str) -> tuple[str, str]:
    """Skill count from the "使い方" table in usage's README, and the period written there. Gets the expected value without going through board."""
    text = (USAGE / "README.md").read_text(encoding="utf-8")
    count = re.search(rf"^\| {name} \| ([^|]+?) \|", text, re.M).group(1)
    since, until = re.search(r"(\d{4}-\d\d-\d\d) 〜 (\d{4}-\d\d-\d\d) の平日", text).groups()
    return count, f"{since} 〜 {until}"


def items(html: str) -> dict[tuple[int, str, str], str]:
    """Items keyed by (level, axis, letter), as the text of the rationale cell."""
    out = {}
    grid = html.split('<table class="grid">', 1)[1].split("</table>", 1)[0]
    for lv, row in re.findall(r'<span class="lv">L(\d)</span></td>(.*?)</tr>', grid, re.S):
        for axis, cell in re.findall(r'<td data-axis="([A-H]) [^"]*"[^>]*>(.*?)</td>', row, re.S):
            for key, body in re.findall(r'<span class="key">(\w)</span>(.*?)</div>', cell, re.S):
                out[(int(lv), axis, key)] = " ".join(re.sub(r"<[^>]+>", " ", htmllib.unescape(body)).split())
    return out


# Guarantee: A row of the review list shows the status, the level of each axis and the person's level.
# Guarantee: A row of the review list shows the decided and total number of verdicts while they are incomplete.
def test_reviews_roster_rows(client):
    html = client.get("/reviews").text
    group = html.split("<h2>🐊 Alice Walker</h2>", 1)[1].split("</section>", 1)[0]
    rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", group.split("<tbody>", 1)[1], re.S):
        rows.append([" ".join(re.sub(r"<[^>]+>", " ", c).split()) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)])
    assert rows == [
        ["🐘 Emma Hughes", "Ready", "", "3", "4", "2", "3", "3", "3", "2", "3", "L3"],
        ["🐻 Ben Carter", "Ready", "", "3", "1", "4", "3", "4", "2", "2", "3", "L1"],
        ["🐬 Daniel Brooks", "In progress", f"11 / {N_ITEMS}", "3", "3", *["…"] * 6, "L3"],
    ]


# Guarantee: On the review page, B items whose evidence is a skill count show the skill counts and the period from the usage data.
def test_skill_usage_only_on_b_items_counting_skills(client):
    count, span = readme_skills("emma-hughes")
    got = items(client.get("/reviews/2026-H2/emma-hughes@example.com").text)
    with_usage = {k for k, v in got.items() if "usage" in v.split()}
    assert with_usage == {(2, "B", "a"), (2, "B", "b"), (4, "B", "a"), (4, "B", "b")}
    for k in with_usage:
        assert f"usage スキル {count}（{span}）" in got[k]
    # Adding usage does not change the level, axis or item text
    assert got[(2, "B", "a")].startswith("指示された手順を回し、標準の形の成果物を出せる。")
    assert len(got) == N_ITEMS


# Guarantee: The review of a person missing from the usage data shows no skill counts.
def test_no_skill_usage_without_usage_row(tmp_path, monkeypatch):
    usage = tmp_path / "usage"
    shutil.copytree(USAGE, usage)
    for p in (usage / "data").glob("*.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        d["members"].pop("emma-hughes@example.com", None)
        p.write_text(json.dumps(d), encoding="utf-8")
    monkeypatch.setenv("BOARD_USAGE_DIR", str(usage))
    drive = tmp_path / "drive"
    shutil.copytree(BOARD / "samples" / "drive", drive)
    monkeypatch.setenv("BOARD_XLSX_DIR", str(drive))
    monkeypatch.setenv("BOARD_SYNC_INTERVAL", "0")
    monkeypatch.setenv("BOARD_DB", ":memory:")
    c = TestClient(create_app(config.load()))
    c.post("/auth/demo", data={"email": "alice-walker@example.com"})
    html = c.get("/reviews/2026-H2/emma-hughes@example.com").text
    assert 'class="ev usage"' not in html
    got = items(html)
    assert len(got) == N_ITEMS and "PR と Issue を読んで確かめた" in got[(2, "B", "a")]


# Guarantee: Skill counts also appear when a person views their own Approved review.
def test_member_sees_own_skill_usage_on_approved_review(client):
    base = "/api/reviews/2026-H2/emma-hughes@example.com/action"
    assert client.post(base, json={"action": "submit"}).status_code == 200
    assert client.post(base, json={"action": "approve"}).status_code == 200
    client.post("/auth/logout")
    client.post("/auth/demo", data={"email": "emma-hughes@example.com"})
    html = client.get("/reviews/2026-H2/emma-hughes@example.com").text
    count, span = readme_skills("emma-hughes")
    shown = re.findall(r'<span class="ev usage"><b>usage</b> スキル ([^（]+)（([^）]+)）', html)
    assert shown == [(count, span)] * 4


# Guarantee: A person's review page shows when and by whom the sheet was last edited.
def test_review_page_shows_sheet_modified_time_and_editor(client):
    db = client.app.state.board.db
    file_id = db.execute("SELECT id FROM files WHERE path LIKE 'reviews/2026-H2/ben-carter%'").fetchone()[0]
    db.execute("UPDATE files SET modified_by = 'Sheet Editor' WHERE id = ?", (file_id,))
    modified = db.execute("SELECT modified FROM files WHERE id = ?", (file_id,)).fetchone()[0]
    from app.main import _when

    html = client.get("/reviews/2026-H2/ben-carter@example.com").text
    assert f"Sheet updated {_when(modified)} by Sheet Editor" in html


# Guarantee: A person's review page shows which definition version the review used.
def test_review_page_shows_ladder_version(client):
    assert "Ladder v1" in client.get("/reviews/2026-H2/ben-carter@example.com").text
