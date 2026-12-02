from __future__ import annotations

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    redirect,
    render_template,
    request,
    url_for,
)

from . import db
from .calendar_file import build_ics

bp = Blueprint("invite", __name__)

MAX_GUESTS = 5


@bp.app_context_processor
def inject_party():
    """Every template gets `party` for free."""
    return {"party": current_app.config["PARTY"]}


@bp.get("/")
def index():
    return render_template("invitation.html", errors={}, form={})


@bp.post("/rsvp")
def rsvp():
    form = {
        "name": request.form.get("name", "").strip(),
        "attending": request.form.get("attending", ""),
        "guests": request.form.get("guests", "0").strip() or "0",
        "contact": request.form.get("contact", "").strip(),
        "message": request.form.get("message", "").strip(),
        "white_elephant": request.form.get("white_elephant", ""),
        "guest_gifts": request.form.get("guest_gifts", "0").strip() or "0",
    }
    party = current_app.config["PARTY"]
    errors: dict[str, str] = {}

    if not form["name"]:
        errors["name"] = "Please tell me who you are."
    elif len(form["name"]) > 80:
        errors["name"] = "That name is a little too long."

    if form["attending"] not in {"yes", "no"}:
        errors["attending"] = "Let me know if you can make it."

    try:
        guests = int(form["guests"])
    except ValueError:
        guests = 0
        errors["guests"] = "Use a number, please."
    if guests < 0 or guests > MAX_GUESTS:
        errors["guests"] = f"Somewhere between 0 and {MAX_GUESTS}."

    if len(form["message"]) > 500:
        errors["message"] = "Keep it under 500 characters."

    playing = form["white_elephant"] == "yes"
    guest_gifts = 0
    if party.white_elephant and form["attending"] == "yes":
        if form["white_elephant"] not in {"yes", "no"}:
            errors["white_elephant"] = "Playing White Elephant, or nah?"
        try:
            guest_gifts = int(form["guest_gifts"])
        except ValueError:
            errors["guest_gifts"] = "Use a number, please."
        if guest_gifts < 0 or guest_gifts > guests:
            errors["guest_gifts"] = "Can't be more than the number of people you're bringing."

    if errors:
        return render_template("invitation.html", errors=errors, form=form), 400

    attending = form["attending"] == "yes"
    db.add_rsvp(
        name=form["name"],
        attending=attending,
        guests=guests if attending else 0,
        contact=form["contact"][:120],
        message=form["message"],
        white_elephant=attending and playing,
        guest_gifts=guest_gifts if attending else 0,
    )
    return redirect(url_for("invite.thanks", coming="1" if attending else "0", who=form["name"]))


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
    party = current_app.config["PARTY"]
    return Response(
        build_ics(party),
        mimetype="text/calendar",
        headers={"Content-Disposition": 'attachment; filename="birthday.ics"'},
    )


@bp.get("/guests")
def guests():
    """Private-ish list for the host: /guests?key=<HOST_KEY>."""
    if request.args.get("key", "") != current_app.config["HOST_KEY"]:
        abort(404)
    return render_template("guests.html", rsvps=db.list_rsvps(), counts=db.head_count())


@bp.get("/healthz")
def healthz():
    return {"status": "ok"}
