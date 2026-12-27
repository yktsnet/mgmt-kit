"""For each combination of role and reviewer assignment, check what is and is not visible.

デモの在籍者：alice-walker は Manager。emma-hughes は chloe-evans・felix-grant・grace-turner の Reviewer で、採用を見られる。
grace-turner は誰の Reviewer でもなく、採用を見られる。ben-carter は誰の Reviewer でもなく、採用を見られない。
"""

import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config
from app.main import create_app

BOARD = Path(__file__).resolve().parent.parent
P = "2026-H2"


@pytest.fixture
def app(tmp_path, monkeypatch):
    drive = tmp_path / "drive"
    shutil.copytree(BOARD / "samples" / "drive", drive)
    monkeypatch.setenv("BOARD_XLSX_DIR", str(drive))
    monkeypatch.setenv("BOARD_SYNC_INTERVAL", "0")
    monkeypatch.setenv("BOARD_DB", ":memory:")
    return create_app(config.load())


def login(app, name: str) -> TestClient:
    c = TestClient(app)
    c.post("/auth/demo", data={"email": f"{name}@example.com"})
    return c


def review(name: str) -> str:
    return f"/reviews/{P}/{name}@example.com"


def approve_grace(app):
    base = f"/api/reviews/{P}/grace-turner@example.com/action"
    assert login(app, "emma-hughes").post(base, json={"action": "submit"}).status_code == 200
    assert login(app, "alice-walker").post(base, json={"action": "approve"}).status_code == 200


# ---- One person's review page


@pytest.mark.parametrize(
    "viewer,subject,status",
    [
        ("alice-walker", "grace-turner", 200),  # Manager sees everything
        ("alice-walker", "ben-carter", 200),
        ("emma-hughes", "grace-turner", 200),  # Their reviewee
        ("emma-hughes", "ben-carter", 403),  # Not their reviewee
        ("grace-turner", "grace-turner", 403),  # Own review is hidden until Approved
        ("ben-carter", "grace-turner", 403),
    ],
)
# Guarantee: A Manager can open everyone's review page.
# Guarantee: A Reviewer can open the review pages of their reviewees.
# Guarantee: Anyone but a Manager gets 403 for the review page of a person they do not review.
# Guarantee: A person cannot open their own review page until it is Approved.
def test_review_page(app, viewer, subject, status):
    assert login(app, viewer).get(review(subject)).status_code == status


# Guarantee: A person viewing their own review does not see its records.
def test_own_review_is_visible_once_approved_without_records(app):
    approve_grace(app)
    html = login(app, "grace-turner").get(review("grace-turner")).text
    assert 'id="record"' not in html
    assert 'id="record"' in login(app, "emma-hughes").get(review("grace-turner")).text


# Guarantee: When an Approved review is reopened, the person can no longer open it.
def test_reopened_review_is_hidden_from_self_again(app):
    approve_grace(app)
    login(app, "alice-walker").post(f"/api/reviews/{P}/grace-turner@example.com/action", json={"action": "reopen"})
    assert login(app, "grace-turner").get(review("grace-turner")).status_code == 403


# ---- Review list


def links(html: str) -> set[str]:
    return {n for n in ("ben-carter", "chloe-evans", "grace-turner", "emma-hughes", "henry-ward") if f"{n}@example.com" in html}


# Guarantee: The review list contains only the people the viewer may see.
def test_review_list_is_narrowed(app):
    assert links(login(app, "alice-walker").get("/reviews").text) == {"ben-carter", "chloe-evans", "grace-turner", "emma-hughes", "henry-ward"}
    assert links(login(app, "emma-hughes").get("/reviews").text) == {"chloe-evans", "grace-turner"}
    approve_grace(app)
    assert links(login(app, "grace-turner").get("/reviews").text) == {"grace-turner"}


# Guarantee: The review list returns 403 to a person with no review to see.
# Guarantee: The review tab is hidden from a person with no review to see.
# Guarantee: The top page sends a person who can see reviews to the review list.
# Guarantee: The top page sends a person who cannot see reviews to the growth page.
def test_review_tab_is_hidden_when_nothing_to_see(app):
    ben = login(app, "ben-carter")
    assert ben.get("/reviews").status_code == 403
    assert 'href="/reviews"' not in ben.get("/now").text
    assert ben.get("/", follow_redirects=False).headers["location"] == "/now"
    # Own review appears once Approved
    grace = login(app, "grace-turner")
    assert grace.get("/reviews").status_code == 403
    approve_grace(app)
    assert grace.get("/reviews").status_code == 200
    assert grace.get("/", follow_redirects=False).headers["location"] == "/reviews"


# Guarantee: The group of people without a Reviewer is shown only to Managers.
def test_unassigned_group_only_for_manager(app):
    assert "Reviewer 未割り当て" in login(app, "alice-walker").get("/reviews").text
    assert "Reviewer 未割り当て" not in login(app, "emma-hughes").get("/reviews").text


# ---- Review API


@pytest.mark.parametrize(
    "viewer,subject,status",
    [
        ("alice-walker", "ben-carter", 200),
        ("emma-hughes", "grace-turner", 200),
        ("emma-hughes", "ben-carter", 403),
        ("grace-turner", "grace-turner", 403),  # The reviewee cannot write to the record
    ],
)
# Guarantee: Only Managers and the assigned Reviewer can write a memo in the records, not the person reviewed.
def test_memo_api(app, viewer, subject, status):
    r = login(app, viewer).post(f"/api/reviews/{P}/{subject}@example.com/memo", json={"body": "x"})
    assert r.status_code == status


# Guarantee: A person who is neither the Reviewer nor a Manager gets 403 when changing the review status.
def test_action_api_refuses_people_who_cannot_see(app):
    r = login(app, "ben-carter").post(f"/api/reviews/{P}/grace-turner@example.com/action", json={"action": "submit"})
    assert r.status_code == 403


# Guarantee: Anyone but the assigned Reviewer and Managers gets 400 when setting the next axis.
def test_growth_api_refuses_member_who_does_not_review(app):
    r = login(app, "ben-carter").post(f"/api/growth/{P}/grace-turner@example.com", json={"axis": "A"})
    assert r.status_code == 400


# ---- Now tab


def now_rows(html: str) -> set[str]:
    return {n for n in ("alice-walker", "ben-carter", "chloe-evans", "grace-turner", "emma-hughes", "henry-ward") if f'data-person="{n}@example.com"' in html}


# Guarantee: The growth page lists everyone for a Manager, self and reviewees for a Reviewer, and only self for a Member.
def test_now_rows_are_narrowed(app):
    assert len(now_rows(login(app, "alice-walker").get("/now").text)) == 6
    assert now_rows(login(app, "emma-hughes").get("/now").text) == {"emma-hughes", "chloe-evans", "grace-turner"}
    assert now_rows(login(app, "ben-carter").get("/now").text) == {"ben-carter"}


# Guarantee: On the growth page, a Member gets a link only to their own page.
def test_usage_tables_on_now_are_narrowed(app):
    html = login(app, "ben-carter").get("/now").text
    assert 'href="/now/ben-carter@example.com"' in html
    assert 'href="/now/emma-hughes@example.com"' not in html


# Guarantee: The link from the growth page to one's own review appears only after it is Approved.
def test_own_level_on_now_waits_for_approval(app):
    c = login(app, "grace-turner")
    assert 'href="/reviews/2026-H2/grace-turner@example.com"' not in c.get("/now").text
    approve_grace(app)
    assert 'href="/reviews/2026-H2/grace-turner@example.com"' in c.get("/now").text


@pytest.mark.parametrize(
    "viewer,subject,status",
    [
        ("alice-walker", "ben-carter", 200),
        ("emma-hughes", "grace-turner", 200),
        ("emma-hughes", "ben-carter", 403),
        ("ben-carter", "ben-carter", 200),
    ],
)
# Guarantee: A person's growth page returns 403 to anyone but that person, Managers and the assigned Reviewer.
def test_now_member_page(app, viewer, subject, status):
    assert login(app, viewer).get(f"/now/{subject}@example.com").status_code == status


# ---- Hiring


# Guarantee: The hiring pages and actions return 403 to anyone but Managers and people given Hiring.
@pytest.mark.parametrize("viewer,status", [("alice-walker", 200), ("emma-hughes", 200), ("grace-turner", 200), ("ben-carter", 403)])
def test_hiring_pages(app, viewer, status):
    c = login(app, viewer)
    assert c.get("/hiring").status_code == status
    assert c.get("/hiring/liam-price@example.com").status_code == status
    r = c.post("/api/hiring/noah-reed@example.com/stage", json={"stage": "最終面接"})
    assert r.status_code == status
    assert c.post("/api/hiring/noah-reed@example.com/memo", json={"body": "x"}).status_code == status


# Guarantee: The hiring tab is shown only to people who can see hiring.
def test_hiring_tab_shows_only_for_those_who_can_see(app):
    assert 'href="/hiring"' in login(app, "grace-turner").get("/now").text
    assert 'href="/hiring"' not in login(app, "ben-carter").get("/now").text


# Guarantee: A person given Hiring in the settings can open the hiring pages.
def test_hiring_flag_is_set_in_settings(app):
    ben = login(app, "ben-carter")
    assert ben.get("/hiring").status_code == 403
    assert login(app, "alice-walker").post("/api/people", json={"email": "ben-carter@example.com", "hiring": True}).status_code == 200
    assert ben.get("/hiring").status_code == 200


# ---- Settings


@pytest.mark.parametrize(
    "url,body",
    [
        ("/api/people", {"email": "ben-carter@example.com", "hiring": True}),
        ("/api/requisitions", {"name": "開発", "count": 3, "target": {"A": 3}}),
        ("/api/definition/version", {}),
        ("/api/definition/item", {"version": 1, "axis": "A", "level": 3, "key": "a", "text": "x"}),
        ("/api/definition/item/delete", {"version": 1, "axis": "A", "level": 3, "key": "a"}),
    ],
)
# Guarantee: The settings page and API return 403 to anyone but Managers.
def test_settings_api_is_manager_only(app, url, body):
    assert login(app, "emma-hughes").post(url, json=body).status_code == 403


# Guarantee: The settings page and API return 403 to anyone but Managers.
def test_settings_is_manager_only(app):
    emma = login(app, "emma-hughes")
    assert emma.get("/settings").status_code == 403
    assert 'href="/settings"' not in emma.get("/now").text
    assert 'data-action="edit"' in login(app, "alice-walker").get("/settings").text


# ---- Files that could not be read


@pytest.mark.parametrize(
    "viewer,candidate,review_path,notice",
    [
        ("alice-walker", True, True, False),  # Manager
        ("emma-hughes", True, False, True),  # Reviewer with Hiring
        ("grace-turner", True, False, False),  # Hiring only
        ("daniel-brooks", False, False, True),  # Reviewer without Hiring, once taken away below
        ("ben-carter", False, False, False),  # Neither
    ],
)
def test_unreadable_files_are_narrowed(app, tmp_path, viewer, candidate, review_path, notice):
    for path in ("candidates/noah-reed", f"reviews/{P}/felix-grant"):
        (tmp_path / "drive" / f"{path}.xlsx").write_bytes(b"not a workbook")
    app.state.board.db.execute("UPDATE people SET hiring = 0 WHERE email = 'daniel-brooks@example.com'")
    html = login(app, viewer).get("/now").text
    assert ("candidates/noah-reed" in html) == candidate
    assert (f"reviews/{P}/felix-grant" in html) == review_path
    assert ("読めない評価のシートがある" in html) == notice


# Guarantee: A Member with no reviewees and no Hiring sees only the growth tab.
def test_plain_member_sees_only_now_tab(app):
    html = login(app, "ben-carter").get("/now").text
    nav = html[html.index('<nav class="top"'):html.index("</nav>")]
    assert [t for t in ("/reviews", "/now", "/hiring", "/settings") if f'href="{t}"' in nav] == ["/now"]


# Guarantee: The demo sign-in page lists each staff member's role, visible tabs and reviewees.
def test_demo_login_lists_what_each_person_can_see(app):
    html = TestClient(app).get("/login").text
    assert "<td class=\"nowrap\">評価・現在地・採用・設定</td>" in html  # alice-walker
    assert "<span class=\"chip\">🐱 Chloe Evans</span><span class=\"chip\">🦊 Felix Grant</span>" in html  # emma-hughes
    assert "<td class=\"nowrap\">現在地</td>" in html  # ben-carter
