"""SQLite store for the values read in. Pages read only from here, not from the source."""

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
  id TEXT PRIMARY KEY,
  path TEXT NOT NULL,
  modified TEXT NOT NULL,
  kind TEXT NOT NULL,
  error TEXT,
  -- Last editor. Available only from Drive
  modified_by TEXT
);
CREATE TABLE IF NOT EXISTS candidates (
  email TEXT PRIMARY KEY,
  file_id TEXT NOT NULL REFERENCES files(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  requisition TEXT NOT NULL,
  -- Ladder version used by the interview verdicts
  version INTEGER NOT NULL,
  applied TEXT,
  source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS interviews (
  email TEXT NOT NULL REFERENCES candidates(email) ON DELETE CASCADE,
  seq INTEGER NOT NULL,
  date TEXT,
  interviewer TEXT NOT NULL,
  note TEXT NOT NULL,
  PRIMARY KEY (email, seq)
);
CREATE TABLE IF NOT EXISTS interview_verdicts (
  email TEXT NOT NULL,
  seq INTEGER NOT NULL,
  item TEXT NOT NULL,
  verdict TEXT NOT NULL,
  note TEXT NOT NULL,
  PRIMARY KEY (email, seq, item),
  FOREIGN KEY (email, seq) REFERENCES interviews(email, seq) ON DELETE CASCADE
);
-- The app holds hiring stages and records. They are not copies rebuilt from sheets, so sync does not delete them
CREATE TABLE IF NOT EXISTS candidate_stages (
  email TEXT PRIMARY KEY,
  stage TEXT NOT NULL,
  at TEXT NOT NULL,
  by TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS candidate_records (
  id INTEGER PRIMARY KEY,
  email TEXT NOT NULL,
  at TEXT NOT NULL,
  by TEXT NOT NULL,
  kind TEXT NOT NULL,
  body TEXT NOT NULL
);
-- The app holds the settings from here down (openings, definition, members). They are not copies rebuilt from sheets, so sync does not delete them
CREATE TABLE IF NOT EXISTS requisitions (
  name TEXT PRIMARY KEY,
  count INTEGER NOT NULL,
  persona TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS requisition_targets (
  name TEXT NOT NULL REFERENCES requisitions(name) ON DELETE CASCADE,
  axis TEXT NOT NULL,
  value INTEGER NOT NULL,
  PRIMARY KEY (name, axis)
);
-- usage totals for the last WINDOW_DAYS days. No one edits them by hand, so they are rebuilt on every aggregation
CREATE TABLE IF NOT EXISTS usage (
  email TEXT PRIMARY KEY,
  since TEXT NOT NULL,
  until TEXT NOT NULL,
  active_days INTEGER NOT NULL,
  cost_usd REAL NOT NULL,
  active_seconds INTEGER NOT NULL,
  sessions INTEGER NOT NULL,
  commits INTEGER NOT NULL,
  pull_requests INTEGER NOT NULL,
  lines_added INTEGER NOT NULL,
  skills INTEGER NOT NULL,
  issues_opened INTEGER NOT NULL
);
-- Definition. Items of 8 axes x 5 levels per version. Old versions are kept so reviews made with them remain readable
CREATE TABLE IF NOT EXISTS definition_items (
  version INTEGER NOT NULL,
  axis TEXT NOT NULL,
  level INTEGER NOT NULL,
  key TEXT NOT NULL,
  text TEXT NOT NULL,
  evidence TEXT NOT NULL,
  PRIMARY KEY (version, axis, level, key)
);
-- Member roster and Reviewer assignments. A Reviewer is someone on the roster
CREATE TABLE IF NOT EXISTS people (
  email TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  evaluator TEXT,
  -- A manager can Approve reviews and see everything
  role TEXT NOT NULL DEFAULT 'member',
  -- Can see hiring (candidates, interview notes). A manager can without it
  hiring INTEGER NOT NULL DEFAULT 0
);
-- One review (one reviewee, one period) and its per-item verdicts
CREATE TABLE IF NOT EXISTS reviews (
  file_id TEXT PRIMARY KEY REFERENCES files(id) ON DELETE CASCADE,
  email TEXT NOT NULL,
  period TEXT NOT NULL,
  version INTEGER NOT NULL,
  reviewer TEXT
);
CREATE TABLE IF NOT EXISTS verdicts (
  file_id TEXT NOT NULL REFERENCES reviews(file_id) ON DELETE CASCADE,
  item TEXT NOT NULL,
  verdict TEXT NOT NULL,
  note TEXT NOT NULL,
  PRIMARY KEY (file_id, item)
);
-- The app holds review states and records. They are not copies rebuilt from sheets, so sync does not delete them
CREATE TABLE IF NOT EXISTS review_states (
  email TEXT NOT NULL,
  period TEXT NOT NULL,
  state TEXT NOT NULL,
  at TEXT NOT NULL,
  by TEXT NOT NULL,
  PRIMARY KEY (email, period)
);
CREATE TABLE IF NOT EXISTS review_records (
  id INTEGER PRIMARY KEY,
  email TEXT NOT NULL,
  period TEXT NOT NULL,
  at TEXT NOT NULL,
  by TEXT NOT NULL,
  kind TEXT NOT NULL,
  body TEXT NOT NULL
);
-- The one axis to raise next. Defaults to the lowest axis; stored only when the Reviewer or a Manager changes it
CREATE TABLE IF NOT EXISTS growth_plans (
  email TEXT NOT NULL,
  period TEXT NOT NULL,
  axis TEXT NOT NULL,
  at TEXT NOT NULL,
  by TEXT NOT NULL,
  PRIMARY KEY (email, period)
);
"""


def connect(path: Path | str) -> sqlite3.Connection:
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    # Candidates and interviews are copies rebuilt from sheets, so recreate them if they have the old shape (scores per axis).
    # Candidate files without rows are read again by sync
    cols = {r[1] for r in db.execute("PRAGMA table_info(candidates)")}
    rebuild = bool(cols) and "version" not in cols
    if rebuild:
        db.executescript("DROP TABLE IF EXISTS interviews; DROP TABLE candidates;")
    db.executescript(SCHEMA)
    # Drop tables and file records that old-shape DBs still hold but nothing reads. Drop the records too, or their errors stay on screen
    db.executescript(
        "DROP TABLE IF EXISTS scores; DROP TABLE IF EXISTS staff; DROP TABLE IF EXISTS personas;"
        "DELETE FROM files WHERE kind IN ('scoresheet', 'personas');"
    )
    # Add columns introduced later to DBs created in an old shape
    cols = {r[1] for r in db.execute("PRAGMA table_info(files)")}
    if "modified_by" not in cols:
        db.execute("ALTER TABLE files ADD COLUMN modified_by TEXT")
    if "hiring" not in {r[1] for r in db.execute("PRAGMA table_info(people)")}:
        db.execute("ALTER TABLE people ADD COLUMN hiring INTEGER NOT NULL DEFAULT 0")
    return db
