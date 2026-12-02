"""Tiny SQLite layer for RSVPs -- stdlib only, no ORM needed."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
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

# columns added after the first RSVPs were already saved
MIGRATIONS = {
    "white_elephant": "ALTER TABLE rsvps ADD COLUMN white_elephant INTEGER NOT NULL DEFAULT 0",
    "guest_gifts": "ALTER TABLE rsvps ADD COLUMN guest_gifts INTEGER NOT NULL DEFAULT 0",
}


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        path = Path(current_app.config["DATABASE"])
        path.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(path, timeout=15)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL")
        g.db.execute("PRAGMA busy_timeout=15000")
    return g.db


def close_db(exc: BaseException | None = None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    db = get_db()
    db.executescript(SCHEMA)
    existing = {row["name"] for row in db.execute("PRAGMA table_info(rsvps)")}
    for column, statement in MIGRATIONS.items():
        if column not in existing:
            db.execute(statement)
    db.commit()


def add_rsvp(
    name: str,
    attending: bool,
    guests: int,
    contact: str,
    message: str,
    white_elephant: bool = False,
    guest_gifts: int = 0,
) -> None:
    db = get_db()
    db.execute(
        "INSERT INTO rsvps"
        " (name, attending, guests, contact, message, white_elephant, guest_gifts, submitted_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            name,
            1 if attending else 0,
            guests,
            contact,
            message,
            1 if white_elephant else 0,
            guest_gifts,
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
        ),
    )
    db.commit()


def list_rsvps() -> list[sqlite3.Row]:
    return get_db().execute("SELECT * FROM rsvps ORDER BY id DESC").fetchall()


def head_count() -> dict[str, int]:
    row = get_db().execute(
        "SELECT"
        " COALESCE(SUM(CASE WHEN attending = 1 THEN 1 + guests ELSE 0 END), 0) AS coming,"
        " COALESCE(SUM(CASE WHEN attending = 0 THEN 1 ELSE 0 END), 0)          AS not_coming,"
        " COUNT(*)                                                            AS replies,"
        " COALESCE(SUM(CASE WHEN attending = 1"
        "                   THEN white_elephant + guest_gifts ELSE 0 END), 0)  AS gifts"
        " FROM rsvps"
    ).fetchone()
    return {
        "coming": row["coming"],
        "not_coming": row["not_coming"],
        "replies": row["replies"],
        "gifts": row["gifts"],
    }


def init_app(app) -> None:
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
