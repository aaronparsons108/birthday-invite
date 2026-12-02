"""All party details live here.

Every value can be overridden with an environment variable (see .env.example),
so you can change the invitation without touching any code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote_plus


def _env(name: str, default: str) -> str:
    value = os.environ.get(name)
    return default if value is None or value.strip() == "" else value.strip()


def _optional(name: str, default: str = "") -> str:
    """Blank means 'hide this bit of the invitation'."""
    return os.environ.get(name, default).strip()


def _fmt_time(dt: datetime) -> str:
    """7:00 PM -- built by hand because %-I is not portable to Windows."""
    return dt.strftime("%I:%M %p").lstrip("0")


def _suffix(n: int) -> str:
    if 10 <= n % 100 <= 20:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def _join(parts: list[str], word: str = "&") -> str:
    """['a'] -> 'a'; ['a','b'] -> 'a & b'; ['a','b','c'] -> 'a, b & c'."""
    if len(parts) <= 1:
        return "".join(parts)
    return ", ".join(parts[:-1]) + f" {word} " + parts[-1]


@dataclass(frozen=True)
class Celebrant:
    name: str
    age: int

    @property
    def ordinal(self) -> str:
        return f"{self.age}{_suffix(self.age)}"


@dataclass(frozen=True)
class Party:
    celebrants: tuple[Celebrant, ...]
    title: str
    tagline: str
    starts_at: datetime
    ends_at: datetime | None
    venue_name: str
    venue_address: str
    venue_search: str
    dress_code: str
    bring: str
    notes: str
    rsvp_deadline: datetime | None
    contact: str
    poster: str = ""
    poster_alt: str = ""
    white_elephant: bool = True
    we_budget: str = ""
    accent: str = "#f2c14e"
    accent_soft: str = "#7b5cff"

    # --- who it's for ----------------------------------------------------
    @property
    def names(self) -> str:
        """Spelled out -- the hero line reads better as "Maya and Jordan"."""
        return _join([c.name for c in self.celebrants], word="and")

    @property
    def ages(self) -> str:
        return _join([str(c.age) for c in self.celebrants])

    @property
    def ordinals(self) -> str:
        return _join([c.ordinal for c in self.celebrants])

    @property
    def turns_line(self) -> str:
        """'Maya turns 21 & Jordan turns 20'"""
        return _join([f"{c.name} turns {c.age}" for c in self.celebrants])

    @property
    def possessive_line(self) -> str:
        """\"Maya's 21st & Jordan's 20th Birthday\""""
        return _join([f"{c.name}'s {c.ordinal}" for c in self.celebrants]) + " Birthday"

    # --- when & where ----------------------------------------------------
    @property
    def date_long(self) -> str:
        return self.starts_at.strftime("%A, %B ") + str(self.starts_at.day)

    @property
    def date_short(self) -> str:
        return self.starts_at.strftime("%b ") + f"{self.starts_at.day}, {self.starts_at.year}"

    @property
    def time_range(self) -> str:
        start = _fmt_time(self.starts_at)
        if self.ends_at is None:
            return f"{start} until late"
        return f"{start} - {_fmt_time(self.ends_at)}"

    @property
    def rsvp_by(self) -> str:
        if self.rsvp_deadline is None:
            return ""
        return self.rsvp_deadline.strftime("%B ") + str(self.rsvp_deadline.day)

    @property
    def map_url(self) -> str:
        return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(
            self.venue_search or self.venue_address
        )

    @property
    def iso_start(self) -> str:
        """Read by the countdown script."""
        return self.starts_at.isoformat()

    # --- loading ---------------------------------------------------------
    @staticmethod
    def parse_celebrants(raw: str) -> tuple[Celebrant, ...]:
        """'Maya:21, Jordan:20' -> two Celebrants, in that order."""
        people = []
        for chunk in raw.split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            name, _, age = chunk.rpartition(":")
            people.append(Celebrant(name.strip(), int(age.strip())))
        if not people:
            raise ValueError("CELEBRANTS must list at least one 'Name:Age' pair")
        return tuple(people)

    @classmethod
    def from_env(cls) -> "Party":
        raw_end = _optional("PARTY_END")
        raw_rsvp = _optional("RSVP_DEADLINE")
        return cls(
            celebrants=cls.parse_celebrants(_env("CELEBRANTS", "Alex:21")),
            title=_env("PARTY_TITLE", "Birthday Party"),
            tagline=_env("PARTY_TAGLINE", "Come celebrate with us."),
            starts_at=datetime.fromisoformat(_env("PARTY_START", "2027-03-06T20:00:00")),
            ends_at=datetime.fromisoformat(raw_end) if raw_end else None,
            venue_name=_env("VENUE_NAME", "TBD"),
            venue_address=_env("VENUE_ADDRESS", ""),
            venue_search=_optional("VENUE_MAP_QUERY"),
            dress_code=_optional("DRESS_CODE"),
            bring=_optional("BRING"),
            notes=_optional("PARTY_NOTES"),
            rsvp_deadline=datetime.fromisoformat(raw_rsvp) if raw_rsvp else None,
            contact=_optional("CONTACT"),
            poster=_optional("POSTER"),
            poster_alt=_optional("POSTER_ALT"),
            white_elephant=_env("WHITE_ELEPHANT", "1") == "1",
            we_budget=_optional("WHITE_ELEPHANT_BUDGET"),
            accent=_env("ACCENT_COLOR", "#f2c14e"),
            accent_soft=_env("ACCENT_COLOR_SOFT", "#7b5cff"),
        )
