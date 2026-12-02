import pytest

from app import create_app
from app.calendar_file import build_ics
from app.config import Party


@pytest.fixture()
def app(tmp_path):
    return create_app(DATABASE=str(tmp_path / "test.sqlite3"), HOST_KEY="secret")


@pytest.fixture()
def client(app):
    return app.test_client()


def test_invitation_page_renders(client, app):
    res = client.get("/")
    assert res.status_code == 200
    assert app.config["PARTY"].venue_name.encode() in res.data


def test_rsvp_yes_is_saved_and_counted(client):
    res = client.post(
        "/rsvp",
        data={"name": "Sam Doe", "attending": "yes", "guests": "2", "contact": "",
              "message": "hi", "white_elephant": "no", "guest_gifts": "0"},
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"See you there, Sam" in res.data

    guests = client.get("/guests?key=secret")
    assert b"Sam Doe" in guests.data
    assert b"<strong>3</strong>" in guests.data  # Sam + 2


def test_rsvp_requires_a_name(client):
    res = client.post("/rsvp", data={"attending": "yes", "guests": "0"})
    assert res.status_code == 400
    assert b"Please tell me who you are." in res.data


def test_guest_list_hidden_without_key(client):
    assert client.get("/guests").status_code == 404
    assert client.get("/guests?key=nope").status_code == 404


def test_calendar_download(client):
    res = client.get("/invite.ics")
    assert res.status_code == 200
    assert res.mimetype == "text/calendar"
    body = res.get_data(as_text=True)
    assert "BEGIN:VEVENT" in body and "DTSTART:" in body


def test_ics_escapes_commas(app):
    ics = build_ics(app.config["PARTY"])
    location = next(line for line in ics.splitlines() if line.startswith("LOCATION:"))
    assert "\\," in location


# --- joint-birthday wording ---------------------------------------------
def test_two_celebrants_read_naturally(monkeypatch):
    monkeypatch.setenv("CELEBRANTS", "Maya:21, Jordan:20")
    party = Party.from_env()
    assert party.names == "Maya and Jordan"
    assert party.ages == "21 & 20"
    assert party.ordinals == "21st & 20th"
    assert party.possessive_line == "Maya's 21st & Jordan's 20th Birthday"
    assert party.turns_line == "Maya turns 21 & Jordan turns 20"


def test_one_celebrant_has_no_ampersand(monkeypatch):
    monkeypatch.setenv("CELEBRANTS", "Alex:21")
    party = Party.from_env()
    assert party.names == "Alex"
    assert party.ordinals == "21st"
    assert party.possessive_line == "Alex's 21st Birthday"


def test_blank_end_time_says_until_late(monkeypatch):
    monkeypatch.setenv("PARTY_START", "2026-09-04T20:00:00")
    monkeypatch.setenv("PARTY_END", "")
    party = Party.from_env()
    assert party.ends_at is None
    assert party.time_range == "8:00 PM until late"
    assert party.date_long == "Friday, September 4"


def test_blank_optional_sections_are_hidden(monkeypatch, tmp_path):
    for key in ("DRESS_CODE", "BRING", "PARTY_NOTES", "CONTACT"):
        monkeypatch.setenv(key, "")
    body = (
        create_app(DATABASE=str(tmp_path / "t.sqlite3"))
        .test_client()
        .get("/")
        .get_data(as_text=True)
    )
    assert "<h2>Wear</h2>" not in body
    assert "<h2>Bring</h2>" not in body
    assert "Good to know" not in body
    assert "Questions?" not in body


def test_filled_optional_sections_appear(monkeypatch, tmp_path):
    monkeypatch.setenv("DRESS_CODE", "Wear something gold")
    body = (
        create_app(DATABASE=str(tmp_path / "t.sqlite3"))
        .test_client()
        .get("/")
        .get_data(as_text=True)
    )
    assert "<h2>Wear</h2>" in body
    assert "Wear something gold" in body


def test_poster_replaces_the_big_type(monkeypatch, tmp_path):
    monkeypatch.setenv("POSTER", "poster.jpg")
    body = (
        create_app(DATABASE=str(tmp_path / "t.sqlite3"))
        .test_client()
        .get("/")
        .get_data(as_text=True)
    )
    assert 'src="/static/img/poster.jpg"' in body
    assert 'property="og:image"' in body        # link previews show the poster
    assert 'class="display"' not in body        # headline type steps aside
    assert 'class="sr-only"' in body            # ...but names stay readable


def test_no_poster_falls_back_to_big_type(monkeypatch, tmp_path):
    monkeypatch.setenv("POSTER", "")
    body = (
        create_app(DATABASE=str(tmp_path / "t.sqlite3"))
        .test_client()
        .get("/")
        .get_data(as_text=True)
    )
    assert "<img class=\"poster\"" not in body
    assert 'class="display"' in body


# --- the drink swap ------------------------------------------------------
def test_swap_rules_and_questions_appear(client):
    body = client.get("/").get_data(as_text=True)
    assert 'id="white-elephant"' in body
    assert "Three steals and a drink is frozen" in body
    assert 'name="white_elephant"' in body
    assert 'id="guest-gifts-field"' in body


def test_swap_can_be_switched_off(monkeypatch, tmp_path):
    monkeypatch.setenv("WHITE_ELEPHANT", "0")
    body = (
        create_app(DATABASE=str(tmp_path / "t.sqlite3"))
        .test_client()
        .get("/")
        .get_data(as_text=True)
    )
    assert 'id="white-elephant"' not in body
    assert 'name="white_elephant"' not in body


def test_gift_count_includes_the_guests_they_bring(client):
    client.post(
        "/rsvp",
        data={"name": "Pat", "attending": "yes", "guests": "2",
              "white_elephant": "yes", "guest_gifts": "2"},
    )
    page = client.get("/guests?key=secret").get_data(as_text=True)
    assert "<strong>3</strong>" in page  # Pat + 2 wrapped drinks


def test_attendee_must_answer_the_swap_question(client):
    res = client.post("/rsvp", data={"name": "Pat", "attending": "yes", "guests": "0"})
    assert res.status_code == 400
    assert "Playing White Elephant, or nah?" in res.get_data(as_text=True)


def test_cannot_bring_more_drinks_than_guests(client):
    res = client.post(
        "/rsvp",
        data={"name": "Pat", "attending": "yes", "guests": "1",
              "white_elephant": "yes", "guest_gifts": "4"},
    )
    assert res.status_code == 400
    assert "more than the number of people you&#39;re bringing" in res.get_data(as_text=True)


def test_regrets_skip_the_swap_question(client):
    res = client.post("/rsvp", data={"name": "Pat", "attending": "no", "guests": "0"})
    assert res.status_code == 302


def test_footer_line_is_gone(client):
    body = client.get("/").get_data(as_text=True)
    assert "birthdays &middot;" not in body
    assert "<footer" not in body
