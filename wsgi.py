"""Entry point for gunicorn (Docker) and for `python wsgi.py` (local dev)."""

from dotenv import load_dotenv

load_dotenv()  # reads .env if present, so party details come from one file

from app import create_app  # noqa: E402  (must run after load_dotenv)

application = create_app()
app = application

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=True)
