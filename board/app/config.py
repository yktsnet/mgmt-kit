"""Read settings from environment variables. With nothing set, run on the dummy data bundled in the repo."""

import os
from dataclasses import dataclass
from pathlib import Path

BOARD = Path(__file__).resolve().parent.parent
REPO = BOARD.parent


def _path(name: str, default: Path) -> Path:
    v = os.environ.get(name)
    return Path(v) if v else default


@dataclass(frozen=True)
class Config:
    source: str
    xlsx_dir: Path
    drive_folder_id: str
    service_account_key: str
    usage_dir: Path
    db_path: str
    # When settings are empty, insert the demo members and openings
    demo: bool
    ladder_md: Path
    google_client_id: str
    allowed_domain: str
    session_key: bytes
    # Who becomes Manager on real Google login. The roster starts empty, so the first Manager is decided here
    managers: frozenset[str]
    # If the last read is older than this many seconds, reload when a page is opened
    sync_interval: float


def _session_key() -> bytes:
    key = os.environ.get("BOARD_SESSION_KEY", "")
    if key:
        return key.encode()
    # Without a key, login state is lost on every restart. That is fine for the demo
    return os.urandom(32)


def load() -> Config:
    source = os.environ.get("BOARD_SOURCE", "xlsx")
    if source not in ("xlsx", "drive"):
        raise SystemExit(f"BOARD_SOURCE must be xlsx or drive, got {source!r}")
    return Config(
        source=source,
        xlsx_dir=_path("BOARD_XLSX_DIR", BOARD / "samples" / "drive"),
        drive_folder_id=os.environ.get("BOARD_DRIVE_FOLDER_ID", ""),
        service_account_key=os.environ.get("BOARD_SERVICE_ACCOUNT_KEY", ""),
        usage_dir=_path("BOARD_USAGE_DIR", REPO / "usage" / "tools" / "usage" / "claude-code"),
        # The app holds the settings, so keep the DB in a file
        db_path=os.environ.get("BOARD_DB", str(BOARD / "data" / "board.db")),
        demo=os.environ.get("BOARD_DEMO", "1" if source == "xlsx" else "0") == "1",
        ladder_md=_path("BOARD_LADDER_MD", REPO / "ladder" / "docs" / "ladder.md"),
        google_client_id=os.environ.get("BOARD_GOOGLE_CLIENT_ID", ""),
        allowed_domain=os.environ.get("BOARD_ALLOWED_DOMAIN", "example.com").lower(),
        session_key=_session_key(),
        managers=frozenset(e.strip().lower() for e in os.environ.get("BOARD_MANAGERS", "").split(",") if e.strip()),
        sync_interval=float(os.environ.get("BOARD_SYNC_INTERVAL", "3" if source == "xlsx" else "60")),
    )
