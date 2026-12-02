# Birthday Invite

A one-page birthday invitation you can host yourself and text to people as a link.
Flask + Jinja templates + SQLite for RSVPs, packaged with Docker.

## What's in it

| Route | What it does |
| --- | --- |
| `/` | The invitation: hero, live countdown, details, RSVP form |
| `POST /rsvp` | Saves the RSVP to SQLite (server-side validation) |
| `/thanks` | Confirmation page |
| `/invite.ics` | Calendar file generated in Python — "Add to calendar" |
| `/guests?key=...` | Your private guest list + head count |
| `/healthz` | Health check for Docker |

Everything guests see (name, date, venue, dress code, colors) comes from `.env` —
see `app/config.py`. No code changes needed to update the party details.
`.env.example` ships with demo data; copy it and make it yours.

**Optional poster:** drop an image in `app/static/img/` and set `POSTER=yourfile.jpg`
in `.env` (keep it under ~400 KB so it loads fast on phones). It replaces the big text
headline and becomes the link-preview image. Leave `POSTER=` blank for the text headline.

## Run it with Docker (the way it'll be hosted)

```bash
cp .env.example .env
```

```bash
docker compose up --build
```

Then open http://localhost:8000 — your guest list is at
http://localhost:8000/guests?key=change-me (change `HOST_KEY` in `.env`).

`./data` is mounted into the container, so RSVPs survive rebuilds, and `./app` is
mounted too, so most edits need no rebuild:

| You changed | To see it |
| --- | --- |
| `app/templates/*.html` | Refresh the browser (needs `DEV=1`, set in docker-compose.yml) |
| `app/static/*` (CSS, JS) | Refresh — hard-refresh `Ctrl+F5` if the browser cached it |
| `app/*.py` | Nothing — `gunicorn --reload` restarts the workers for you |
| `.env` | `docker compose up -d --force-recreate` |
| `requirements.txt` or `Dockerfile` | `docker compose up -d --build` |

`DEV=1` is what makes template edits live: without it Jinja caches every template
in memory and your edit is invisible until the container restarts. Leave it off
when you host this for real.

## Run it without Docker

```powershell
py -m venv .venv; .\.venv\Scripts\python -m pip install -r requirements-dev.txt
```

```powershell
copy .env.example .env; .\.venv\Scripts\python wsgi.py
```

## Tests

```powershell
.\.venv\Scripts\python -m pytest
```

## Going live later

The container listens on port 8000 and is stateless apart from `./data`, so any
host that runs a Docker image works (Fly.io, Railway, a $5 VPS behind Caddy or
Nginx). Before you share links: set a real `HOST_KEY`, and put HTTPS in front of it.
