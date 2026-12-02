"""Tiny SQLite layer for RSVPs -- stdlib only, no ORM needed."""

from __future__ import annotations

import sqlite3
import time
from datetime import UTC, datetime
from pathlib import Path

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS rsvps (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL,
    attending    INTEGER NOT NULL,        -- 1 yes / 0 no
    guests       INTEGER NOT NULL DEFAULT 0,
    contact      TEXT    NOT NULL DEFAULT '',
    message      TEXT    NOT NULL DEFAULT '',
    submitted_at TEXT    NOT NULL
);
"""

# Columns added after the first RSVPs were saved. Add a feature that stores
# something new? Add one line here and existing databases upgrade on startup.
MIGRATIONS = {
    "white_elephant": "ALTER TABLE rsvps ADD COLUMN white_elephant INTEGER NOT NULL DEFAULT 0",
    "guest_gifts": "ALTER TABLE rsvps ADD COLUMN guest_gifts INTEGER NOT NULL DEFAULT 0",
    "answer": "ALTER TABLE rsvps ADD COLUMN answer TEXT NOT NULL DEFAULT ''",
}

INSERT = """
INSERT INTO rsvps
    (name, attending, guests, contact, message,
     white_elephant, guest_gifts, answer, submitted_at)
VALUES
    (:name, :attending, :guests, :contact, :message,
     :white_elephant, :guest_gifts, :answer, :submitted_at)
"""

HEAD_COUNT = """
SELECT COUNT(*)                                                        AS replies,
       COALESCE(SUM(CASE WHEN attending THEN 1 + guests ELSE 0 END), 0) AS coming,
       COALESCE(SUM(CASE WHEN attending THEN 0 ELSE 1 END), 0)          AS not_coming,
       COALESCE(SUM(CASE WHEN attending
                         THEN white_elephant + guest_gifts ELSE 0 END), 0) AS gifts
FROM rsvps
"""


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        path = Path(current_app.config["DATABASE"])
        path.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(path, timeout=15)
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(exc: BaseException | None = None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    """Create and upgrade the schema. Every gunicorn worker runs this as it boots --
    all at once on a fresh server -- so it has to be safe to run concurrently."""
    db = get_db()
    # BEGIN IMMEDIATE takes the write lock up front: one worker creates and
    # migrates, the others wait (connect timeout) and then find it already done.
    db.execute("BEGIN IMMEDIATE")
    db.execute(SCHEMA)
    existing = {row["name"] for row in db.execute("PRAGMA table_info(rsvps)")}
    for column, statement in MIGRATIONS.items():
        if column not in existing:
            db.execute(statement)
    db.commit()
    # WAL lets guests load the page while someone is RSVPing. The mode is saved
    # in the file, so set it once here; switching needs a moment when no sibling
    # worker holds the file, which SQLite reports as "locked" instead of waiting.
    for attempt in range(50):
        try:
            db.execute("PRAGMA journal_mode=WAL")
            return
        except sqlite3.OperationalError as err:
            if "locked" not in str(err) or attempt == 49:
                raise
            time.sleep(0.1)


def add_rsvp(rsvp: dict) -> None:
    submitted_at = datetime.now(UTC).isoformat(timespec="seconds")
    get_db().execute(INSERT, {**rsvp, "submitted_at": submitted_at})
    get_db().commit()


def list_rsvps() -> list[sqlite3.Row]:
    return get_db().execute("SELECT * FROM rsvps ORDER BY id DESC").fetchall()


def head_count() -> dict[str, int]:
    return dict(get_db().execute(HEAD_COUNT).fetchone())


def init_app(app) -> None:
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
