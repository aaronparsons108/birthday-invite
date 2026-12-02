"""Build an .ics file in pure Python so guests can add the party to a calendar."""

from __future__ import annotations

from datetime import datetime, timedelta

from .config import Party


def _stamp(dt: datetime) -> str:
    return dt.strftime("%Y%m%dT%H%M%S")


def _escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(";", r"\;")
        .replace(",", r"\,")
        .replace("\n", r"\n")
    )


def build_ics(party: Party, now: datetime | None = None) -> str:
    end = party.ends_at or (party.starts_at + timedelta(hours=4))
    slug = party.names.lower().replace(" & ", "-").replace(", ", "-").replace(" ", "")
    uid = f"{_stamp(party.starts_at)}-{slug}-birthday@birthday-invite"
    summary = party.possessive_line

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//birthday-invite//EN",
        "CALSCALE:GREGORIAN",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{_stamp(now or datetime.now())}",
        f"DTSTART:{_stamp(party.starts_at)}",
        f"DTEND:{_stamp(end)}",
        f"SUMMARY:{_escape(summary)}",
        f"LOCATION:{_escape(party.venue_name + ', ' + party.venue_address)}",
        f"DESCRIPTION:{_escape((party.tagline + ' ' + party.notes).strip())}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"
