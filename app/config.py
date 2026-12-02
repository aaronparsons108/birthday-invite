"""All party details live here.

Every value comes from an environment variable (see .env.example), so you can
change the invitation without touching any code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import quote_plus


def env(name: str, default: str = "") -> str:
    """The variable, stripped; blank or missing falls back to `default`."""
    return os.environ.get(name, "").strip() or default


def env_list(name: str, default: str = "") -> tuple[str, ...]:
    """'a, b,c' -> ('a', 'b', 'c')"""
    return tuple(item.strip() for item in env(name, default).split(",") if item.strip())


def env_date(name: str, default: str = "") -> datetime | None:
    raw = env(name, default)
    return datetime.fromisoformat(raw) if raw else None


# How long the party runs when PARTY_END is blank (calendar entry, countdown).
DEFAULT_LENGTH = timedelta(hours=6)
DEFAULT_SECTIONS = "poster, hero, countdown, details, schedule, white_elephant, rsvp"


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
    starts_at: datetime
    title: str = "Birthday Party"
    tagline: str = "Come celebrate with us."
    ends_at: datetime | None = None
    rsvp_deadline: datetime | None = None
    venue_name: str = "TBD"
    venue_address: str = ""
    venue_search: str = ""
    dress_code: str = ""
    bring: str = ""
    notes: str = ""
    contact: str = ""
    poster: str = ""
    poster_alt: str = ""
    sections: tuple[str, ...] = ()
    schedule: tuple[tuple[str, str], ...] = ()
    max_guests: int = 5
    rsvp_question: str = ""
    gift: str = "gift"
    gift_budget: str = ""
    accent: str = "#f2c14e"
    accent_soft: str = "#7b5cff"

    # --- which sections are on --------------------------------------------
    @property
    def show_poster(self) -> bool:
        return bool(self.poster) and "poster" in self.sections

    @property
    def white_elephant(self) -> bool:
        return "white_elephant" in self.sections

    @property
    def question_label(self) -> str:
        """'Song request? (one track...)' -> 'Song request?' for the guest-list header."""
        return self.rsvp_question.split("(")[0].strip()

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
    def possessive_line(self) -> str:
        """\"Maya's 21st & Jordan's 20th Birthday\""""
        return _join([f"{c.name}'s {c.ordinal}" for c in self.celebrants]) + " Birthday"

    @property
    def a_gift(self) -> str:
        """'a drink', 'an ornament' -- the swap rules read naturally either way."""
        return ("an " if self.gift[:1] in "aeiou" else "a ") + self.gift

    # --- when & where ----------------------------------------------------
    @property
    def date_long(self) -> str:
        return self.starts_at.strftime("%A, %B ") + str(self.starts_at.day)

    @property
    def ends(self) -> datetime:
        return self.ends_at or self.starts_at + DEFAULT_LENGTH

    @property
    def time_range(self) -> str:
        start = _fmt_time(self.starts_at)
        return f"{start} - {_fmt_time(self.ends_at)}" if self.ends_at else f"{start} until late"

    @property
    def rsvp_by(self) -> str:
        if self.rsvp_deadline is None:
            return ""
        return self.rsvp_deadline.strftime("%B ") + str(self.rsvp_deadline.day)

    @property
    def map_url(self) -> str:
        query = self.venue_search or self.venue_address or self.venue_name
        return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(query)

    @property
    def iso_start(self) -> str:
        """Read by the countdown script."""
        return self.starts_at.isoformat()

    # --- loading ---------------------------------------------------------
    @staticmethod
    def parse_celebrants(raw: str) -> tuple[Celebrant, ...]:
        """'Maya:21, Jordan:20' -> two Celebrants, in that order."""
        people = []
        for chunk in filter(None, (c.strip() for c in raw.split(","))):
            name, _, age = chunk.rpartition(":")
            people.append(Celebrant(name.strip(), int(age)))
        if not people:
            raise ValueError("CELEBRANTS must list at least one 'Name:Age' pair")
        return tuple(people)

    @staticmethod
    def parse_schedule(raw: str) -> tuple[tuple[str, str], ...]:
        """'8:00 PM | Doors; 9:30 PM | Cake' -> (('8:00 PM', 'Doors'), ('9:30 PM', 'Cake'))"""
        items = []
        for chunk in filter(None, (c.strip() for c in raw.split(";"))):
            time, _, what = chunk.rpartition("|")
            items.append((time.strip(), what.strip()))
        return tuple(items)

    @classmethod
    def from_env(cls) -> Party:
        return cls(
            celebrants=cls.parse_celebrants(env("CELEBRANTS", "Alex:21")),
            starts_at=env_date("PARTY_START", "2027-03-06T20:00:00"),
            title=env("PARTY_TITLE", cls.title),
            tagline=env("PARTY_TAGLINE", cls.tagline),
            ends_at=env_date("PARTY_END"),
            rsvp_deadline=env_date("RSVP_DEADLINE"),
            venue_name=env("VENUE_NAME", cls.venue_name),
            venue_address=env("VENUE_ADDRESS"),
            venue_search=env("VENUE_MAP_QUERY"),
            dress_code=env("DRESS_CODE"),
            bring=env("BRING"),
            notes=env("PARTY_NOTES"),
            contact=env("CONTACT"),
            poster=env("POSTER"),
            poster_alt=env("POSTER_ALT"),
            sections=env_list("SECTIONS", DEFAULT_SECTIONS),
            schedule=cls.parse_schedule(env("SCHEDULE")),
            max_guests=int(env("MAX_GUESTS", str(cls.max_guests))),
            rsvp_question=env("RSVP_QUESTION"),
            gift=env("WHITE_ELEPHANT_GIFT", cls.gift).lower(),
            gift_budget=env("WHITE_ELEPHANT_BUDGET"),
            accent=env("ACCENT_COLOR", cls.accent),
            accent_soft=env("ACCENT_COLOR_SOFT", cls.accent_soft),
        )
