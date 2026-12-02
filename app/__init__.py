from __future__ import annotations

import hashlib
import os
from pathlib import Path

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from . import db
from .config import Party

EXAMPLE_HOST_KEY = "change-me"


def create_app(**overrides) -> Flask:
    app = Flask(__name__)
    behind_proxy = os.environ.get("TRUST_PROXY", "0") == "1"
    app.config.update(
        PARTY=Party.from_env(),
        DATABASE=os.environ.get("DATABASE_PATH", "data/rsvps.sqlite3"),
        # Blank HOST_KEY switches the guest list off entirely.
        HOST_KEY=os.environ.get("HOST_KEY", "").strip(),
        # DEV=1 makes Jinja re-read templates from disk on every request, so
        # editing a .html file shows up on refresh with no restart.
        TEMPLATES_AUTO_RELOAD=os.environ.get("DEV", "0") == "1",
        # Static URLs carry ?v=<mtime> (below), so browsers can cache them for
        # a year and still pick up an edited stylesheet immediately.
        SEND_FILE_MAX_AGE_DEFAULT=0 if os.environ.get("DEV") == "1" else 31536000,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=behind_proxy,  # production runs behind HTTPS
    )
    app.config.update(overrides)
    # The host's login cookie is signed with a key derived from HOST_KEY:
    # nothing extra to configure, and changing HOST_KEY logs everyone out.
    app.secret_key = hashlib.sha256(f"session:{app.config['HOST_KEY']}".encode()).hexdigest()

    # Caddy/ALB terminates TLS and forwards; without this, url_for(_external=True)
    # builds http:// links to the container's own address.
    if behind_proxy:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    if app.config["HOST_KEY"] == EXAMPLE_HOST_KEY and not app.config["TEMPLATES_AUTO_RELOAD"]:
        app.logger.warning("HOST_KEY is still the example value -- set a long random one")

    check_sections(app)
    db.init_app(app)

    @app.url_defaults
    def bust_static_cache(endpoint: str, values: dict) -> None:
        """/static/css/style.css -> /static/css/style.css?v=1733112345"""
        if endpoint == "static" and "filename" in values:
            path = Path(app.static_folder, values["filename"])
            if path.is_file():
                values["v"] = int(path.stat().st_mtime)

    from .routes import bp

    app.register_blueprint(bp)
    return app


def check_sections(app: Flask) -> None:
    """Fail at startup, not mid-party, if SECTIONS names a template that isn't there."""
    available = {p.stem for p in Path(app.root_path, "templates", "sections").glob("*.html")}
    unknown = [s for s in app.config["PARTY"].sections if s not in available]
    if unknown:
        raise ValueError(f"SECTIONS lists {unknown}; available: {sorted(available)}")
