"""Login. Verify the ID token from Sign in with Google and keep the login state in a signed cookie.

Only accounts in the allowed Google Workspace domain that belong to someone on the roster get in.
The demo skips Google: you pick one person from the roster and log in.
"""

import base64
import hashlib
import hmac
import json
import time

COOKIE = "board_session"
SESSION_TTL = 7 * 24 * 3600


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def issue(key: bytes, email: str, now: float | None = None) -> str:
    payload = _b64(json.dumps({"e": email, "x": int((now or time.time()) + SESSION_TTL)}).encode())
    sig = _b64(hmac.new(key, payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{sig}"


def verify(key: bytes, value: str | None, now: float | None = None) -> str | None:
    """Return the email if the signature and expiry are valid."""
    if not value or "." not in value:
        return None
    payload, sig = value.split(".", 1)
    expected = _b64(hmac.new(key, payload.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(_unb64(payload))
    except ValueError:
        return None
    if data.get("x", 0) < (now or time.time()):
        return None
    return data.get("e")


def verify_google(credential: str, client_id: str, domain: str) -> str | None:
    """Verify the ID token and return the email if it is a Workspace account in the allowed domain."""
    from google.auth.transport import requests as grequests
    from google.oauth2 import id_token

    try:
        claims = id_token.verify_oauth2_token(credential, grequests.Request(), client_id)
    except ValueError:
        return None
    # Only Workspace accounts have hd. Checking just the email suffix would also let personal Google accounts through
    if claims.get("hd") != domain or not claims.get("email_verified"):
        return None
    email = str(claims.get("email", "")).lower()
    return email if email.endswith(f"@{domain}") else None
