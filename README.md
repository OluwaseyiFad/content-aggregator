# content-aggregator

A Django site that collects technology news from dozens of RSS feeds into one place, alongside a personal blog.

Visitors don't need an account. Everything public is readable straight away, and the site owner signs in privately through the Django admin to write blog posts.

## What's on the site

- **Tech News:** articles grouped into Artificial Intelligence, Cyber Security, Software Development, Python, UI & UX, Mobile & PC, Crypto and Job Updates.
- **Personal Blog:** posts with code snippets and image galleries, plus progress boards.
- **Owner tools:** a dashboard with feed health and recent posts. Manage feeds in Django admin and pick public or private when creating a board.

## Stack

Python 3.12 · Django 5.2 LTS · PostgreSQL · feedparser · Gunicorn · WhiteNoise · Docker

## Run it locally

```bash
git clone https://github.com/OluwaseyiFad/content-aggregator.git
cd content-aggregator

python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# SQLite for local development; no database server needed
export DEVELOPMENT_MODE=True DEBUG=True

python manage.py migrate
python manage.py createsuperuser
python manage.py fetch_feeds
python manage.py runserver
```

Then open http://localhost:8000. Sign in at `/admin/` to see the owner tools. Both the blog and admin editors accept HTML and can insert uploaded images.

### Refreshing feeds

The first migration run adds the default feeds. Enable, disable or edit them in **Django admin → RSS feeds**. The owner dashboard shows the most recent attempt, success and error for each feed.

```bash
python manage.py fetch_feeds            # fetch enabled feeds
python manage.py fetch_feeds --cleanup  # also delete articles older than 30 days
```

The importer skips unavailable feeds and stores articles without depending on publisher images. It exits with an error if every enabled feed fails. Schedule the command with cron or your host's scheduled tasks. If you prefer Celery, start Redis and run `celery -A content_aggregator worker` and `celery -A content_aggregator beat` instead.

## Deploy

The Docker image collects static files at build time, runs migrations at startup, and serves Django on port 8000.

1. Set `DATABASE_URL`, `SECRET_KEY`, `ALLOWED_HOSTS`, and `CSRF_TRUSTED_ORIGINS`.
2. Put Gunicorn behind your HTTPS proxy and keep port 8000 private. Have the proxy discard any client-supplied `X-Forwarded-Proto` and set its own value. Set a request body limit of 24 MB at the proxy if available.
3. Mount persistent storage at `/app/media`. For a separate media origin, route a hostname on a different registrable domain to the same container and set `MEDIA_ORIGIN`. That host serves only raster images under `/media/`. To serve those files independently, set `SERVE_MEDIA=False` and point the media host at the same storage.
4. Schedule `python manage.py fetch_feeds` every 12 hours and optionally run it with `--cleanup` weekly.

### Owner sign-in

Production requires an authenticator or recovery code at `/admin/login/`. Existing staff accounts need to enroll after the migration. Run these commands from a private container shell:

```bash
python manage.py createsuperuser             # only if you don't already have an owner account
python manage.py setup_owner_otp owner       # import the printed setup URI into an authenticator
python manage.py addstatictoken owner        # store the one-time recovery code somewhere private
```

Replace `owner` with your username. Keep the setup URI and recovery code out of logs and chat. Too many failed sign-in attempts trigger a 15-minute lockout.

### Environment variables

| Variable | Required | Purpose |
|---|---|---|
| `DATABASE_URL` | Yes (production) | PostgreSQL connection string |
| `SECRET_KEY` | Yes (production) | Stable, randomly generated Django secret key |
| `ALLOWED_HOSTS` | Yes | Comma-separated hostnames, e.g. `news.example.com` |
| `CSRF_TRUSTED_ORIGINS` | Yes | Full origins, e.g. `https://news.example.com` |
| `MEDIA_ORIGIN` | No | Separate HTTPS origin for uploads, e.g. `https://example-media.com` |
| `SERVE_MEDIA` | No | Serve uploaded images from Django (default `True`) |
| `DEVELOPMENT_MODE` | No | `True` selects SQLite and development defaults |
| `DEBUG` | No | `True` only for local development (default `False`) |

To check production settings, run `python manage.py check --deploy --fail-level WARNING` inside the container.

## Tests

```bash
DEVELOPMENT_MODE=True DEBUG=True python manage.py test
```

GitHub Actions runs the tests and audits `requirements.txt`. Regenerate the pins from `requirements.in` with `uv pip compile requirements.in --upgrade --python-version 3.12 --no-header --no-annotate -o requirements.txt`.
