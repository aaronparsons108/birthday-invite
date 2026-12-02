import csv
import io
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest

from app import create_app, db
from app.calendar_file import build_ics
from app.config import Party


@pytest.fixture()
def app(tmp_path):
    return create_app(DATABASE=str(tmp_path / "test.sqlite3"), HOST_KEY="secret")


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def page(monkeypatch, tmp_path):
    """page(DRESS_CODE="gold") -> the invitation HTML rendered with those env vars."""

    def render(**env: str) -> str:
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        app = create_app(DATABASE=str(tmp_path / "page.sqlite3"), HOST_KEY="secret")
        return app.test_client().get("/").get_data(as_text=True)

    return render


def guest_list(client, key="secret") -> str:
    return client.get(f"/guests?key={key}", follow_redirects=True).get_data(as_text=True)


def rsvp(client, **fields):
    data = {"name": "Pat", "attending": "yes", "guests": "0", **fields}
    return client.post("/rsvp", data=data)


# --- pages ---------------------------------------------------------------
def test_invitation_page_renders(client, app):
    res = client.get("/")
    assert res.status_code == 200
    assert app.config["PARTY"].venue_name.encode() in res.data


def test_blank_optional_sections_are_hidden(page):
    body = page(DRESS_CODE="", BRING="", PARTY_NOTES="", CONTACT="")
    for gone in ("<h2>Wear</h2>", "<h2>Bring</h2>", "Good to know", "Questions?"):
        assert gone not in body


def test_filled_optional_sections_appear(page):
    body = page(DRESS_CODE="Wear something gold")
    assert "<h2>Wear</h2>" in body
    assert "Wear something gold" in body


def test_poster_replaces_the_big_type(page):
    body = page(POSTER="poster.jpg")
    assert 'src="/static/img/poster.jpg"' in body
    assert 'property="og:image"' in body  # link previews show the poster
    assert 'class="display"' not in body  # headline type steps aside
    assert 'class="sr-only"' in body  # ...but names stay readable


def test_no_poster_falls_back_to_big_type(page):
    body = page(POSTER="")
    assert '<img class="poster"' not in body
    assert 'class="display"' in body


# --- sections ------------------------------------------------------------
def test_sections_render_in_the_order_listed(page):
    body = page(SECTIONS="rsvp, details, hero")
    assert body.index('id="rsvp"') < body.index('class="details') < body.index('class="hero')


def test_unknown_section_fails_at_startup(monkeypatch, tmp_path):
    monkeypatch.setenv("SECTIONS", "hero, karaoke")
    with pytest.raises(ValueError, match="karaoke"):
        create_app(DATABASE=str(tmp_path / "t.sqlite3"))


def test_info_only_invite_has_no_rsvp(monkeypatch, tmp_path):
    monkeypatch.setenv("SECTIONS", "hero, details")
    client = create_app(DATABASE=str(tmp_path / "t.sqlite3")).test_client()
    body = client.get("/").get_data(as_text=True)
    assert "<form" not in body
    assert 'href="#rsvp"' not in body  # no button pointing at nothing
    assert rsvp(client).status_code == 404


def test_poster_file_is_ignored_without_its_section(page):
    body = page(POSTER="poster.jpg", SECTIONS="hero, details, rsvp")
    assert '<img class="poster"' not in body
    assert 'class="display"' in body  # the big type comes back


def test_countdown_is_its_own_section(page):
    body = page(PARTY_START="2027-03-06T20:00:00", PARTY_END="2027-03-07T01:00:00")
    assert 'data-start="2027-03-06T20:00:00"' in body
    assert 'data-end="2027-03-07T01:00:00"' in body
    assert 'id="countdown"' not in page(SECTIONS="hero, details, rsvp")


def test_countdown_end_defaults_to_six_hours(page):
    body = page(PARTY_START="2027-03-06T20:00:00", PARTY_END="")
    assert 'data-end="2027-03-07T02:00:00"' in body


def test_schedule_parses_time_and_label():
    assert Party.parse_schedule("8:00 PM | Doors open; ; Cake") == (
        ("8:00 PM", "Doors open"),
        ("", "Cake"),  # time is optional
    )


def test_schedule_section_lists_each_item(page):
    body = page(SCHEDULE="8:00 PM | Doors open; 10:30 PM | Cake")
    assert body.count("<li><time>") == 2
    assert "<time>10:30 PM</time><span>Cake</span>" in body


def test_blank_schedule_hides_the_section(page):
    assert 'id="schedule"' not in page(SCHEDULE="")


def test_no_footer_line(client):
    body = client.get("/").get_data(as_text=True)
    assert "<footer" not in body


# --- RSVPs ---------------------------------------------------------------
def test_rsvp_yes_is_saved_and_counted(client):
    res = rsvp(client, name="Sam Doe", guests="2", message="hi", white_elephant="no")
    assert res.status_code == 302
    assert b"See you there, Sam" in client.get(res.location).data

    guests = guest_list(client)
    assert "Sam Doe" in guests
    assert "<strong>3</strong>" in guests  # Sam + 2


def test_rsvp_requires_a_name(client):
    res = rsvp(client, name="")
    assert res.status_code == 400
    assert b"Please tell me who you are." in res.data


@pytest.mark.parametrize("guests", ["-1", "6", "two"])
def test_rsvp_rejects_bad_guest_counts(client, guests):
    assert rsvp(client, guests=guests, white_elephant="no").status_code == 400


def test_plus_one_cap_is_configurable(monkeypatch, tmp_path):
    monkeypatch.setenv("MAX_GUESTS", "2")
    client = create_app(DATABASE=str(tmp_path / "t.sqlite3")).test_client()
    assert "(up to 2 extra)" in client.get("/").get_data(as_text=True)
    assert rsvp(client, guests="3", white_elephant="no").status_code == 400
    assert rsvp(client, guests="2", white_elephant="no").status_code == 302


def test_invite_only_mode_drops_plus_ones(monkeypatch, tmp_path):
    monkeypatch.setenv("MAX_GUESTS", "0")
    client = create_app(DATABASE=str(tmp_path / "t.sqlite3"), HOST_KEY="secret").test_client()
    body = client.get("/").get_data(as_text=True)
    assert 'name="guests"' not in body
    assert 'id="guest-gifts-field"' not in body
    assert rsvp(client, guests="4", white_elephant="no").status_code == 302  # ignored, not an error
    counts = guest_list(client)
    assert "<strong>1</strong><span>heads coming</span>" in counts  # just Pat, not Pat + 4


def test_bots_that_fill_the_honeypot_are_dropped(client):
    res = rsvp(
        client, name="Totally Real Person", white_elephant="no", website="http://spam.example"
    )
    assert res.status_code == 302  # looks like it worked...
    assert "/thanks" in res.location
    assert b"Totally Real Person" not in guest_list(client).encode()  # ...but it didn't


def test_honeypot_field_is_hidden_from_people(client):
    body = client.get("/").get_data(as_text=True)
    assert '<div class="hp" aria-hidden="true">' in body
    assert 'name="website" tabindex="-1"' in body


def test_regrets_skip_the_swap_question(client):
    assert rsvp(client, attending="no").status_code == 302


def test_custom_question_is_asked_and_answered(monkeypatch, tmp_path):
    monkeypatch.setenv("RSVP_QUESTION", "Song request? (one track that gets you dancing)")
    client = create_app(DATABASE=str(tmp_path / "t.sqlite3"), HOST_KEY="secret").test_client()
    assert 'name="answer"' in client.get("/").get_data(as_text=True)
    rsvp(client, white_elephant="no", answer="September - Earth, Wind & Fire")
    guests = guest_list(client)
    assert "<th>Song request?</th>" in guests
    assert "September - Earth, Wind &amp; Fire" in guests


def test_no_question_no_field(page):
    assert 'name="answer"' not in page(RSVP_QUESTION="")


def test_old_databases_are_migrated(tmp_path):
    """A database from before a column existed gains it on startup, rows intact."""
    path = tmp_path / "old.sqlite3"
    with closing(sqlite3.connect(path)) as old:
        old.executescript(db.SCHEMA)
        old.execute("INSERT INTO rsvps (name, attending, submitted_at) VALUES ('Old Pal', 1, 'x')")
        old.commit()
    client = create_app(DATABASE=str(path), HOST_KEY="secret").test_client()
    with closing(sqlite3.connect(path)) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(rsvps)")}
    assert set(db.MIGRATIONS) <= columns
    assert b"Old Pal" in guest_list(client).encode()


def test_workers_can_boot_at_the_same_time(tmp_path):
    """gunicorn starts every worker at once, each setting up the same new database.
    This used to fail now and then with 'database is locked'."""
    for round_ in range(5):
        path = str(tmp_path / f"race{round_}.sqlite3")
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda _, p=path: create_app(DATABASE=p), range(8)))  # no exception
        with closing(sqlite3.connect(path)) as conn:
            assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_guest_list_hidden_without_key(client):
    assert client.get("/guests").status_code == 404
    assert client.get("/guests?key=nope").status_code == 404


def test_host_key_is_swapped_for_a_cookie(client):
    res = client.get("/guests?key=secret")
    assert res.status_code == 302 and res.location == "/guests"  # key leaves the URL
    page = client.get("/guests")  # the cookie is enough from now on
    assert page.status_code == 200
    assert page.headers["Cache-Control"] == "no-store"
    assert "noindex" in page.headers["X-Robots-Tag"]


def test_blank_host_key_disables_the_guest_list(tmp_path):
    client = create_app(DATABASE=str(tmp_path / "t.sqlite3"), HOST_KEY="").test_client()
    assert client.get("/guests?key=").status_code == 404
    assert client.get("/guests").status_code == 404


def test_changing_the_host_key_logs_the_host_out(tmp_path):
    db_path = str(tmp_path / "t.sqlite3")
    old = create_app(DATABASE=db_path, HOST_KEY="old-key").test_client()
    old.get("/guests?key=old-key")
    new = create_app(DATABASE=db_path, HOST_KEY="new-key").test_client()
    new.set_cookie("session", old.get_cookie("session").value)  # replay the old cookie
    assert new.get("/guests").status_code == 404


# --- guest list export ---------------------------------------------------
def test_csv_export_needs_the_host_cookie(client):
    assert client.get("/guests.csv").status_code == 404
    guest_list(client)  # log in
    res = client.get("/guests.csv")
    assert res.status_code == 200
    assert res.mimetype == "text/csv"
    assert 'filename="guest-list.csv"' in res.headers["Content-Disposition"]
    assert res.headers["Cache-Control"] == "no-store"


def test_csv_matches_the_table_and_defuses_formulas(client):
    rsvp(
        client,
        name='=HYPERLINK("http://evil")',
        guests="1",
        white_elephant="yes",
        guest_gifts="1",
        message="see you!",
    )
    guest_list(client)
    text = client.get("/guests.csv").get_data(as_text=True)
    header, row = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    assert header == ["Name", "Going", "Plus", "Swap", "Contact", "Note", "Replied (UTC)"]
    assert row[0].startswith("'=")  # opens as text in Excel/Sheets, not a live formula
    assert row[1:4] == ["Yes", "1", "2"]
    assert text.startswith("﻿")  # Excel reads it as UTF-8


def test_columns_follow_the_features(monkeypatch, tmp_path):
    monkeypatch.setenv("SECTIONS", "hero, details, rsvp")  # no gift swap
    monkeypatch.setenv("MAX_GUESTS", "0")
    monkeypatch.setenv("RSVP_QUESTION", "Dietary needs?")
    client = create_app(DATABASE=str(tmp_path / "t.sqlite3"), HOST_KEY="secret").test_client()
    rsvp(client)
    page = guest_list(client)
    assert "<th>Swap</th>" not in page and "<th>Plus</th>" not in page
    assert "<th>Dietary needs?</th>" in page


def test_static_urls_are_cache_busted(client):
    body = client.get("/").get_data(as_text=True)
    assert "/static/css/style.css?v=" in body
    assert "/static/js/countdown.js?v=" in body


# --- calendar ------------------------------------------------------------
def test_calendar_download(client):
    res = client.get("/invite.ics")
    assert res.status_code == 200
    assert res.mimetype == "text/calendar"
    body = res.get_data(as_text=True)
    assert "BEGIN:VEVENT" in body and "DTSTART:" in body


def test_ics_follows_the_spec(monkeypatch):
    monkeypatch.setenv("CELEBRANTS", "Maya:21, Jordan:20")
    monkeypatch.setenv("PARTY_NOTES", "Park on the street, buzz 4B. " * 6)  # long line
    ics = build_ics(Party.from_env(), url="https://example.com/")
    lines = ics.split("\r\n")
    assert all(len(line.encode()) <= 75 for line in lines)  # folded
    assert any(line.startswith("UID:") and "maya-and-jordan@" in line for line in lines)
    assert next(line for line in lines if line.startswith("DTSTAMP:")).endswith("Z")
    assert "URL:https://example.com/" in lines


def test_google_calendar_link(client):
    body = client.get("/").get_data(as_text=True)
    assert "https://calendar.google.com/calendar/render?action=TEMPLATE" in body
    assert "dates=20270306T200000%2F20270307T020000" in body  # demo start + 6h


def test_ics_escapes_commas(monkeypatch):
    monkeypatch.setenv("VENUE_ADDRESS", "123 Main St, Springfield")
    ics = build_ics(Party.from_env())
    location = next(line for line in ics.splitlines() if line.startswith("LOCATION:"))
    assert "\\," in location


# --- wording -------------------------------------------------------------
def test_two_celebrants_read_naturally(monkeypatch):
    monkeypatch.setenv("CELEBRANTS", "Maya:21, Jordan:20")
    party = Party.from_env()
    assert party.names == "Maya and Jordan"
    assert party.ages == "21 & 20"
    assert party.ordinals == "21st & 20th"
    assert party.possessive_line == "Maya's 21st & Jordan's 20th Birthday"


def test_one_celebrant_has_no_ampersand(monkeypatch):
    monkeypatch.setenv("CELEBRANTS", "Alex:21")
    party = Party.from_env()
    assert party.names == "Alex"
    assert party.ordinals == "21st"
    assert party.possessive_line == "Alex's 21st Birthday"


@pytest.mark.parametrize("age, ordinal", [(1, "1st"), (12, "12th"), (21, "21st"), (113, "113th")])
def test_ordinals(age, ordinal, monkeypatch):
    monkeypatch.setenv("CELEBRANTS", f"Alex:{age}")
    assert Party.from_env().ordinals == ordinal


def test_blank_end_time_says_until_late(monkeypatch):
    monkeypatch.setenv("PARTY_START", "2026-09-04T20:00:00")
    monkeypatch.setenv("PARTY_END", "")
    party = Party.from_env()
    assert party.ends_at is None
    assert party.time_range == "8:00 PM until late"
    assert party.date_long == "Friday, September 4"


# --- white elephant ------------------------------------------------------
def test_swap_rules_and_questions_appear(page):
    body = page()
    assert 'id="white-elephant"' in body
    assert "Three steals and a gift is frozen" in body
    assert "except every gift is" not in body  # plain gifts need no caveat
    assert 'name="white_elephant"' in body
    assert 'id="guest-gifts-field"' in body


@pytest.mark.parametrize(
    "gift, phrase",
    [
        ("drink", "except every gift is a drink"),
        ("Ornament", "Three steals and an ornament is frozen"),
    ],
)
def test_swap_rules_follow_the_gift_type(page, gift, phrase):
    body = page(WHITE_ELEPHANT_GIFT=gift)
    assert phrase in body
    assert f"I&rsquo;m bringing a wrapped {gift.lower()}" in body


def test_swap_budget_is_optional(page):
    assert "keep it around $25" in page(WHITE_ELEPHANT_BUDGET="$25")
    assert "keep it around" not in page(WHITE_ELEPHANT_BUDGET="")


def test_swap_can_be_switched_off(page):
    body = page(SECTIONS="hero, details, rsvp")
    assert 'id="white-elephant"' not in body
    assert 'name="white_elephant"' not in body


def test_gift_count_includes_the_guests_they_bring(client):
    rsvp(client, guests="2", white_elephant="yes", guest_gifts="2")
    page = guest_list(client)
    assert "<strong>3</strong>" in page  # Pat + 2 wrapped gifts


def test_attendee_must_answer_the_swap_question(client):
    res = rsvp(client)
    assert res.status_code == 400
    assert "Playing White Elephant, or nah?" in res.get_data(as_text=True)


def test_cannot_bring_more_gifts_than_guests(client):
    res = rsvp(client, guests="1", white_elephant="yes", guest_gifts="4")
    assert res.status_code == 400
    assert "more than the number of people you&#39;re bringing" in res.get_data(as_text=True)
