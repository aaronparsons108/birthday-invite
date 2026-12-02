"""Calendar links: an RFC 5545 .ics file (Apple, Outlook, most phones) and a
Google Calendar template URL. Both use floating times -- no timezone -- so the
event lands at the party's local time in whatever calendar opens it.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import urlencode

from .config import Party


def _stamp(dt: datetime) -> str:
    return dt.strftime("%Y%m%dT%H%M%S")


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", r"\;").replace(",", r"\,").replace("\n", r"\n")


def _fold(line: str) -> str:
    """RFC 5545 3.1: lines over 75 octets continue on the next line after a space."""
    out, current = [], ""
    for char in line:
        if len((current + char).encode()) > 75:
            out.append(current)
            current = " "
        current += char
    return "\r\n".join(out + [current])


def _details(party: Party, url: str = "") -> str:
    return " ".join(filter(None, [party.tagline, party.notes, f"RSVP: {url}" if url else ""]))


def build_ics(party: Party, url: str = "", now: datetime | None = None) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", party.names.lower()).strip("-")
    stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//birthday-invite//EN",
        "CALSCALE:GREGORIAN",
        "BEGIN:VEVENT",
        f"UID:{_stamp(party.starts_at)}-{slug}@birthday-invite",
        f"DTSTAMP:{_stamp(stamp)}Z",  # the one field the spec requires in UTC
        f"DTSTART:{_stamp(party.starts_at)}",
        f"DTEND:{_stamp(party.ends)}",
        f"SUMMARY:{_escape(party.possessive_line)}",
        f"LOCATION:{_escape(', '.join(filter(None, [party.venue_name, party.venue_address])))}",
        f"DESCRIPTION:{_escape(_details(party, url))}",
        *([f"URL:{url}"] if url else []),
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


def google_calendar_url(party: Party, url: str = "") -> str:
    params = {
        "action": "TEMPLATE",
        "text": party.possessive_line,
        "dates": f"{_stamp(party.starts_at)}/{_stamp(party.ends)}",
        "location": ", ".join(filter(None, [party.venue_name, party.venue_address])),
        "details": _details(party, url),
    }
    return "https://calendar.google.com/calendar/render?" + urlencode(params)
