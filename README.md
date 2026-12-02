# Birthday Invite

[![CI](https://github.com/aaronparsons108/birthday-invite/actions/workflows/ci.yml/badge.svg)](https://github.com/aaronparsons108/birthday-invite/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776ab)
![Flask 3](https://img.shields.io/badge/flask-3-000000)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

A self-hosted party invitation you share as a link. Guests get a page with a
live countdown, the details, a plan for the night and an RSVP form. You get a private
guest list with head counts and a CSV export.

I built it for a real joint birthday party, used it to collect the RSVPs, then
turned it into a template: every detail lives in one `.env` file, and every part
of the page is a section you can reorder, turn off or delete.

<p>
  <img src="docs/screenshots/phone-invite.png" width="260" alt="Invite: names, ages, countdown, when and where">
  <img src="docs/screenshots/phone-plan.png" width="260" alt="The plan for the night and the white elephant rules">
  <img src="docs/screenshots/phone-rsvp.png" width="260" alt="RSVP form">
</p>

<img src="docs/screenshots/guest-list.png" width="790" alt="Host guest list with head counts and a CSV download">

## Features

**For guests**
- Big-type hero, or your own poster image, with link previews for texts and group chats
- Live countdown that switches to "it's happening" at start time and "that's a wrap" at the end
- When, where (with a Maps link), dress code, notes, and the plan for the night as a timeline
- Add to calendar as an `.ics` file or as a Google Calendar link
- RSVP with plus-ones, an optional custom question ("Song request?"), and friendly validation
- Optional white elephant gift swap: rules plus its own RSVP questions, for any gift type

**For the host**
- Private guest list: head count, declines, gift count, every answer
- One-click CSV export, safe against spreadsheet formula injection
- Spam bots are dropped by a honeypot field, so guests never see a CAPTCHA
- One person or several: "Maya and Jordan · 21 & 20" reads naturally either way

**Under the hood**
- About 670 lines of Python: Flask, Jinja, and SQLite with no ORM
- 55 tests, ruff linting, and CI that builds and smoke-tests the Docker image
- Production stack: gunicorn behind Caddy with automatic HTTPS ([DEPLOY.md](DEPLOY.md))

## Quick start

You need Docker. The demo settings work as they are.

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:8000. The guest list is at
http://localhost:8000/guests?key=change-me. Change `HOST_KEY` before you share
the link anywhere.

<details>
<summary>Without Docker</summary>

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
python wsgi.py
```
</details>

## Make it yours

Everything is set in `.env`. Restart the app (`docker compose up -d --force-recreate`)
after editing it.

| Setting | What it does |
| --- | --- |
| `SECTIONS` | Which sections render, top to bottom (see below) |
| `CELEBRANTS` | `Name:Age` pairs, e.g. `Maya:21, Jordan:20` |
| `PARTY_TITLE`, `PARTY_TAGLINE` | The headline and the line under it |
| `PARTY_START`, `PARTY_END` | Local time, `2027-03-06T20:00:00`. A blank end means "until late" (6 hours) |
| `RSVP_DEADLINE` | Shown as "RSVP by ..." when set |
| `VENUE_NAME`, `VENUE_ADDRESS`, `VENUE_MAP_QUERY` | Where, plus what the Maps link searches for |
| `DRESS_CODE`, `BRING`, `PARTY_NOTES`, `CONTACT` | Optional details; blank hides them |
| `SCHEDULE` | `8:00 PM \| Doors open; 10:30 PM \| Cake` |
| `MAX_GUESTS` | Plus-ones per RSVP. `0` makes it invite-only |
| `RSVP_QUESTION` | One extra question on the form |
| `WHITE_ELEPHANT_GIFT`, `WHITE_ELEPHANT_BUDGET` | What people bring to the swap (gift, drink, book, ...) and the price |
| `POSTER`, `POSTER_ALT` | An image in `app/static/img/` that replaces the big type |
| `ACCENT_COLOR`, `ACCENT_COLOR_SOFT` | The two colors of the gradient |
| `HOST_KEY` | Unlocks the guest list. Blank switches it off |

### Sections

The page is a loop over `SECTIONS`. Each name is one small file in
[`app/templates/sections/`](app/templates/sections).

| Section | Shows | Hidden automatically when |
| --- | --- | --- |
| `poster` | Your poster image | `POSTER` is blank |
| `hero` | Names, ages, title, RSVP button | - |
| `countdown` | Live timer, then "happening now", then "that's a wrap" | - |
| `details` | When, where, extras, calendar buttons | - |
| `schedule` | The plan for the night | `SCHEDULE` is blank |
| `white_elephant` | Gift swap rules + two RSVP questions | - |
| `rsvp` | The form. Leave it out for an info-only page | - |

Reorder the list to reorder the page. To drop a feature, remove its name. To
add one, create `sections/yours.html` and add `yours` to `SECTIONS`. Every
template gets the `party` object, so `{{ party.date_long }}` and friends just work.
A typo in `SECTIONS` stops the app at startup with a list of valid names.

## How it works

```mermaid
flowchart LR
    Guest -->|HTTPS| Caddy --> App["gunicorn + Flask"] --> DB[("SQLite<br>rsvps.sqlite3")]
    Env[".env"] -.->|Party.from_env| App
```

```
app/
  config.py         Party: every setting from .env, plus the wording helpers
  routes.py         Pages, RSVP validation (parse_rsvp), host login, CSV
  db.py             SQLite schema, migrations, queries
  guest_list.py     Column definitions shared by the table and the CSV
  calendar_file.py  RFC 5545 .ics builder and the Google Calendar link
  templates/sections/  One file per page section
tests/              pytest, using Flask's test client
```

A few decisions worth explaining:

- **Config is data.** `Party` is a frozen dataclass built once at startup. Templates
  only read from it, and wording like "an ornament" vs "a drink" or "Maya's 21st &
  Jordan's 20th" lives in tested Python properties.
- **Schema changes are migrations.** New columns go in `db.MIGRATIONS`, and existing
  databases upgrade on startup without losing RSVPs. A test proves it.
- **The host key is used once.** `/guests?key=...` is checked in constant time,
  swapped for a signed cookie, and removed from the URL. The cookie's signing key
  comes from `HOST_KEY`, so rotating the key logs everyone out.
- **Static files are cache-busted.** URLs carry `?v=<mtime>`, so browsers can cache
  CSS and JS for a year and still pick up an edit right away.

## Tests and linting

```bash
pytest
ruff check .
ruff format --check .
```

CI runs all three on every push and pull request. It runs the tests on Python 3.12
(the oldest supported) and 3.15 (what the Docker image runs), then builds the
production image, starts it, and checks the pages. See
[`.github/workflows/ci.yml`](.github/workflows/ci.yml).

## Deploying

[DEPLOY.md](DEPLOY.md) walks through a small server with Docker, Caddy and a domain,
about $12 a month, plus how to tear it all down after the party so the bills stop.

## License

[MIT](LICENSE)
