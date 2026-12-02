"""The host's view of the RSVPs: one column list feeds both the HTML table and
the CSV export, so they can't drift apart. Columns follow the party's
features -- no gift swap, no Swap column."""

from __future__ import annotations

import csv
import io
from collections.abc import Callable
from sqlite3 import Row

from .config import Party

Column = tuple[str, Callable[[Row], object]]


def columns(party: Party) -> list[Column]:
    cols: list[Column] = [
        ("Name", lambda r: r["name"]),
        ("Going", lambda r: "Yes" if r["attending"] else "No"),
    ]
    if party.max_guests:
        cols.append(("Plus", lambda r: r["guests"] or ""))
    if party.white_elephant:
        cols.append(("Swap", lambda r: (r["white_elephant"] + r["guest_gifts"]) or ""))
    cols.append(("Contact", lambda r: r["contact"]))
    if party.rsvp_question:
        cols.append((party.question_label, lambda r: r["answer"]))
    cols.append(("Note", lambda r: r["message"]))
    cols.append(("Replied (UTC)", lambda r: r["submitted_at"][:16].replace("T", " ")))
    return cols


def _cell(value: object) -> object:
    """Guests type these values. A name like '=HYPERLINK(...)' would run as a
    formula when the host opens the file in Excel or Sheets, so defuse it."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def to_csv(rows: list[Row], cols: list[Column]) -> str:
    out = io.StringIO()
    out.write("﻿")  # byte-order mark, so Excel reads the file as UTF-8
    writer = csv.writer(out)
    writer.writerow(label for label, _ in cols)
    writer.writerows([_cell(get(row)) for _, get in cols] for row in rows)
    return out.getvalue()
