from __future__ import annotations

import hmac

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    make_response,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from . import db, guest_list
from .calendar_file import build_ics, google_calendar_url
from .config import Party

bp = Blueprint("invite", __name__)

# A field real guests never see. Bots that fill in every input fill this too.
HONEYPOT = "website"


@bp.app_context_processor
def inject_party():
    """Every template gets `party` (and its Google Calendar link) for free."""
    party = current_app.config["PARTY"]
    return {
        "party": party,
        "google_calendar": google_calendar_url(party, _home()),
        "honeypot": HONEYPOT,
    }


def _home() -> str:
    return url_for("invite.index", _external=True)


def _count(raw: str, low: int, high: int) -> int | None:
    """'2' -> 2 if it is a whole number in [low, high], else None."""
    try:
        value = int(raw or 0)
    except ValueError:
        return None
    return value if low <= value <= high else None


def parse_rsvp(form: dict[str, str], party: Party) -> tuple[dict, dict[str, str]]:
    """Validate a submitted RSVP form. Returns (clean row for the db, errors)."""
    errors: dict[str, str] = {}
    name, attending = form.get("name", ""), form.get("attending")

    if not name:
        errors["name"] = "Please tell me who you are."
    elif len(name) > 80:
        errors["name"] = "That name is a little too long."
    if attending not in {"yes", "no"}:
        errors["attending"] = "Let me know if you can make it."
    cap = party.max_guests
    guests = _count(form.get("guests"), 0, cap) if cap else 0  # no field when cap is 0
    if guests is None:
        errors["guests"] = f"Somewhere between 0 and {cap}."
    if len(form.get("message", "")) > 500:
        errors["message"] = "Keep it under 500 characters."
    if len(form.get("answer", "")) > 200:
        errors["answer"] = "Keep it under 200 characters."

    coming = attending == "yes"
    playing, gifts = False, 0
    if party.white_elephant and coming:
        playing = form.get("white_elephant") == "yes"
        if form.get("white_elephant") not in {"yes", "no"}:
            errors["white_elephant"] = "Playing White Elephant, or nah?"
        gifts = _count(form.get("guest_gifts"), 0, guests or 0)
        if gifts is None:
            errors["guest_gifts"] = "Can't be more than the number of people you're bringing."

    row = {
        "name": name,
        "attending": coming,
        "guests": guests if coming else 0,
        "contact": form.get("contact", "")[:120],
        "message": form.get("message", ""),
        "white_elephant": playing,
        "guest_gifts": gifts or 0,
        "answer": form.get("answer", "") if party.rsvp_question else "",
    }
    return row, errors


@bp.get("/")
def index():
    return render_template("invitation.html", errors={}, form={})


@bp.post("/rsvp")
def rsvp():
    if "rsvp" not in current_app.config["PARTY"].sections:
        abort(404)
    form = {key: value.strip() for key, value in request.form.items()}
    if form.get(HONEYPOT):
        # Look like a success so the bot moves on, but keep it off the guest list.
        current_app.logger.warning("Dropped an RSVP that filled the honeypot field")
        return redirect(url_for("invite.thanks", coming=1))
    row, errors = parse_rsvp(form, current_app.config["PARTY"])
    if errors:
        return render_template("invitation.html", errors=errors, form=form), 400
    db.add_rsvp(row)
    return redirect(url_for("invite.thanks", coming=int(row["attending"]), who=row["name"]))


@bp.get("/thanks")
def thanks():
    who = request.args.get("who", "").strip()[:80]
    return render_template(
        "thanks.html",
        coming=request.args.get("coming") == "1",
        first_name=who.split(" ")[0] if who else "",
    )


@bp.get("/invite.ics")
def invite_ics():
    return Response(
        build_ics(current_app.config["PARTY"], url=_home()),
        mimetype="text/calendar",
        headers={"Content-Disposition": 'attachment; filename="birthday.ics"'},
    )


def _host_only() -> None:
    """404 (not 403 -- don't confirm the page exists) unless this browser logged in."""
    if not (current_app.config["HOST_KEY"] and session.get("host")):
        abort(404)


def _private(body: str, mimetype: str = "text/html") -> Response:
    response = make_response(body)
    response.mimetype = mimetype
    response.headers.update(
        {
            "Cache-Control": "no-store",  # no copies in shared or browser caches
            "X-Robots-Tag": "noindex, nofollow",
            "Referrer-Policy": "no-referrer",
        }
    )
    return response


@bp.get("/guests")
def guests():
    """The host's guest list. Open /guests?key=<HOST_KEY> once; a signed cookie
    remembers you and the key is dropped from the address bar and history."""
    host_key = current_app.config["HOST_KEY"]
    if "key" in request.args:
        if host_key and hmac.compare_digest(request.args["key"].encode(), host_key.encode()):
            session["host"] = True
            return redirect(url_for("invite.guests"))
        abort(404)
    _host_only()
    party = current_app.config["PARTY"]
    page = render_template(
        "guests.html",
        rsvps=db.list_rsvps(),
        counts=db.head_count(),
        columns=guest_list.columns(party),
    )
    return _private(page)


@bp.get("/guests.csv")
def guests_csv():
    """The same table as a spreadsheet, for seating charts and thank-you notes."""
    _host_only()
    rows = guest_list.to_csv(db.list_rsvps(), guest_list.columns(current_app.config["PARTY"]))
    response = _private(rows, mimetype="text/csv")
    response.headers["Content-Disposition"] = 'attachment; filename="guest-list.csv"'
    return response


@bp.get("/healthz")
def healthz():
    return {"status": "ok"}
