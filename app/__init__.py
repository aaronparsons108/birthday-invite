from __future__ import annotations

import os

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from . import db
from .config import Party


def create_app(**overrides) -> Flask:
    app = Flask(__name__)
    app.config.update(
        PARTY=Party.from_env(),
        DATABASE=os.environ.get("DATABASE_PATH", "data/rsvps.sqlite3"),
        HOST_KEY=os.environ.get("HOST_KEY", "letmein"),
        # DEV=1 makes Jinja re-read templates from disk on every request, so
        # editing a .html file shows up on refresh with no restart.
        TEMPLATES_AUTO_RELOAD=os.environ.get("DEV", "0") == "1",
    )
    app.config.update(overrides)

    # Caddy/ALB terminates TLS and forwards; without this, url_for(_external=True)
    # builds http:// links to the container's own address.
    if os.environ.get("TRUST_PROXY", "0") == "1":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)

    from .routes import bp

    app.register_blueprint(bp)
    return app
