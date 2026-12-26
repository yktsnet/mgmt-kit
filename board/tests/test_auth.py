import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import auth, config
from app.main import create_app

BOARD = Path(__file__).resolve().parent.parent
KEY = b"k" * 32


def make(tmp_path, monkeypatch, **env):
    drive = tmp_path / "drive"
    shutil.copytree(BOARD / "samples" / "drive", drive)
    monkeypatch.setenv("BOARD_XLSX_DIR", str(drive))
    monkeypatch.setenv("BOARD_DB", ":memory:")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    return TestClient(create_app(config.load()))


# Guarantee: A tampered or expired sign-in cookie is refused.
def test_session_round_trip_and_tamper():
    v = auth.issue(KEY, "a@example.com", now=1000)
    assert auth.verify(KEY, v, now=1001) == "a@example.com"
    assert auth.verify(b"x" * 32, v, now=1001) is None
    assert auth.verify(KEY, v[:-2] + "aa", now=1001) is None
    assert auth.verify(KEY, v, now=1000 + auth.SESSION_TTL + 1) is None


# Guarantee: Opening a page without signing in leads to the sign-in page.
# Guarantee: Calling the API without signing in returns 401.
def test_pages_require_login(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch)
    r = c.get("/settings", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"] == "/login"
    assert c.post("/api/definition/version").status_code == 401


# Guarantee: In the demo, choosing a staff member is enough to sign in.
# Guarantee: In the demo, Sign out ends the session.
def test_demo_login_and_logout(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch)
    assert "Alice Walker" in c.get("/login").text
    c.post("/auth/demo", data={"email": "alice-walker@example.com"})
    html = c.get("/reviews").text
    assert "Sign out" in html and "Manager" in html
    c.post("/auth/logout")
    assert c.get("/reviews", follow_redirects=False).status_code == 307


# Guarantee: The demo sign-in refuses a person who is not on the staff list with 403.
def test_demo_login_rejects_unknown_person(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch)
    assert c.post("/auth/demo", data={"email": "nobody@example.com"}).status_code == 403


# Guarantee: Outside the demo, the demo sign-in entrance is closed.
def test_demo_entrance_is_closed_outside_demo(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch, BOARD_DEMO="0")
    assert c.post("/auth/demo", data={"email": "alice-walker@example.com"}).status_code == 404
    assert "在籍者から1人を選んで" not in c.get("/login").text


@pytest.mark.parametrize(
    "verified,expect",
    [("alice-walker@example.com", 303), (None, 403), ("stranger@example.com", 303)],
)
# Guarantee: Google sign-in refuses a person who fails verification with 403.
def test_google_login(tmp_path, monkeypatch, verified, expect):
    c = make(tmp_path, monkeypatch, BOARD_GOOGLE_CLIENT_ID="cid")
    monkeypatch.setattr(auth, "verify_google", lambda credential, client_id, domain: verified)
    r = c.post("/auth/google", data={"credential": "token"}, follow_redirects=False)
    assert r.status_code == expect


# Guarantee: Google sign-in refuses a personal account whose ID token has no domain (hd).
# Guarantee: Google sign-in refuses an account whose email is not verified.
def test_verify_google_checks_workspace_domain(monkeypatch):
    from google.oauth2 import id_token

    claims = {"hd": "example.com", "email_verified": True, "email": "A@example.com"}
    monkeypatch.setattr(id_token, "verify_oauth2_token", lambda *a, **k: claims)
    assert auth.verify_google("t", "cid", "example.com") == "a@example.com"
    # Personal Google accounts have no hd
    monkeypatch.setattr(id_token, "verify_oauth2_token", lambda *a, **k: {**claims, "hd": None})
    assert auth.verify_google("t", "cid", "example.com") is None
    monkeypatch.setattr(id_token, "verify_oauth2_token", lambda *a, **k: {**claims, "email_verified": False})
    assert auth.verify_google("t", "cid", "example.com") is None


def google_login(c, monkeypatch, email):
    monkeypatch.setattr(auth, "verify_google", lambda credential, client_id, domain: email)
    return c.post("/auth/google", data={"credential": "token"}, follow_redirects=False)


# Guarantee: A person who first signs in with Google is added to the staff as a Member.
def test_first_google_login_adds_member_outside_demo(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch, BOARD_GOOGLE_CLIENT_ID="cid", BOARD_DEMO="0")
    # Outside the demo, the login cookie has Secure
    c.base_url = "https://testserver"
    assert google_login(c, monkeypatch, "new.person@example.com").status_code == 303
    # A Member with no reviewees and no hiring, so only the Now tab is shown
    html = c.get("/now").text
    assert ">new.person<" in html and 'href="/settings"' not in html and 'href="/hiring"' not in html
    assert c.get("/settings").status_code == 403


# Guarantee: A person listed in BOARD_MANAGERS becomes a Manager on sign-in.
# Guarantee: A person raised to Manager does not drop back to Member on a later sign-in.
def test_managers_env_makes_manager_and_never_demotes(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch, BOARD_GOOGLE_CLIENT_ID="cid", BOARD_DEMO="0", BOARD_MANAGERS=" Boss@example.com ,other@example.com")
    # Outside the demo, the login cookie has Secure
    c.base_url = "https://testserver"
    assert google_login(c, monkeypatch, "boss@example.com").status_code == 303
    assert c.get("/settings").status_code == 200
    google_login(c, monkeypatch, "member@example.com")
    r = c.post("/api/people", json={"email": "member@example.com", "role": "manager"})
    assert r.status_code == 403
    # Even after a Manager promotes a Member to Manager in Settings, the next login does not demote them
    google_login(c, monkeypatch, "boss@example.com")
    assert c.post("/api/people", json={"email": "member@example.com", "role": "manager"}).status_code == 200
    google_login(c, monkeypatch, "member@example.com")
    assert c.get("/settings").status_code == 200


# Guarantee: Google sign-in refuses an account whose ID token domain (hd) differs from BOARD_ALLOWED_DOMAIN.
def test_verify_google_rejects_other_workspace_domain(monkeypatch):
    from google.oauth2 import id_token

    claims = {"hd": "other.example", "email_verified": True, "email": "a@example.com"}
    monkeypatch.setattr(id_token, "verify_oauth2_token", lambda *a, **k: claims)
    assert auth.verify_google("t", "cid", "example.com") is None


# Guarantee: Outside the demo, the sign-in cookie is marked Secure.
def test_session_cookie_is_secure_outside_demo(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch, BOARD_GOOGLE_CLIENT_ID="cid", BOARD_DEMO="0")
    c.base_url = "https://testserver"
    r = google_login(c, monkeypatch, "alice-walker@example.com")
    cookie = r.headers["set-cookie"]
    assert cookie.startswith(f"{auth.COOKIE}=") and "secure" in cookie.lower()


# Guarantee: When BOARD_SESSION_KEY is empty, a new key is made on every start.
def test_empty_session_key_is_regenerated_on_each_start(monkeypatch):
    monkeypatch.setenv("BOARD_SESSION_KEY", "")
    assert config.load().session_key != config.load().session_key


# Guarantee: When BOARD_SOURCE is drive, the demo sign-in is not used.
# Guarantee: When BOARD_SOURCE is drive, the demo staff are not used.
def test_drive_source_has_no_demo_login_or_demo_people(tmp_path, monkeypatch):
    from app import main
    from app.sources.xlsx_folder import XlsxFolderSource

    monkeypatch.delenv("BOARD_DEMO", raising=False)
    monkeypatch.setattr(main, "make_source", lambda cfg: XlsxFolderSource(tmp_path / "empty"))
    c = make(tmp_path, monkeypatch, BOARD_SOURCE="drive")
    assert c.post("/auth/demo", data={"email": "alice-walker@example.com"}).status_code == 404
    assert c.app.state.board.db.execute("SELECT count(*) FROM people").fetchone()[0] == 0
