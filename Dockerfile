FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY wsgi.py .

# RSVPs live here; compose mounts a volume over it so they survive rebuilds.
ENV DATABASE_PATH=/srv/data/rsvps.sqlite3
RUN useradd --create-home --uid 10001 invite \
    && mkdir -p /srv/data \
    && chown -R invite:invite /srv
USER invite

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
  CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/healthz')"

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-", "wsgi:application"]
