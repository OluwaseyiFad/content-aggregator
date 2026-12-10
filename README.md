# content-aggregator

A Django site that collects technology news from dozens of RSS feeds into one place, alongside a personal blog.

Visitors don't need an account. Everything public is readable straight away, and the site owner signs in privately through the Django admin to write blog posts.

## What's on the site

- **Tech News:** articles pulled from RSS feeds and grouped into Artificial Intelligence, Cyber Security, Software Development, UI & UX, Mobile & PC, Crypto and Job Updates. Feeds are refreshed every 12 hours, and articles older than 30 days are cleaned up weekly.
- **Personal Blog:** posts with code snippets and image galleries, plus progress boards.
- **Owner tools:** a dashboard with feed and content stats, and the Django admin for managing feeds and posts. They appear in the menu only after you sign in at `/admin/`.

## Stack

Python 3.12 · Django 4.2 · PostgreSQL · feedparser · gunicorn · WhiteNoise · Docker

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
python manage.py createsuperuser   # your owner account, used at /admin/
python manage.py fetch_feeds       # pull articles once (takes about a minute)
python manage.py runserver
```

Then open http://localhost:8000.

### Refreshing feeds

`fetch_feeds` fetches every feed group once. Feeds that are unreachable or time out (20 seconds each) are skipped and logged, and the rest still save.

```bash
python manage.py fetch_feeds            # fetch all feed groups
python manage.py fetch_feeds --cleanup  # also delete articles older than 30 days
```

Run it on a schedule (cron, or your host's scheduled tasks) instead of keeping background workers running. The Celery tasks in `blog/tasks.py` still work if you prefer Celery locally: start Redis, then `celery -A content_aggregator worker` and `celery -A content_aggregator beat`.

## Deploy

The included `Dockerfile` builds a small production image: static files are collected at build time, migrations run on start, and gunicorn serves the app with one threaded worker.

It currently runs on **Coolify**:

| Piece | Setup |
|---|---|
| App | Dockerfile build, port 8000, capped at 384 MB RAM and 0.5 CPU |
| Database | Coolify PostgreSQL 16 (Alpine), private, capped at 256 MB RAM |
| Uploads | Persistent volume mounted at `/app/media` |
| Feed refresh | Scheduled task `python manage.py fetch_feeds` every 12 hours |
| Cleanup | Weekly scheduled task that runs `cleanup_old_content` |

No Celery worker, Celery Beat or Redis is needed in production.

### Environment variables

| Variable | Required | Purpose |
|---|---|---|
| `DATABASE_URL` | Yes (production) | PostgreSQL connection string |
| `SECRET_KEY` | Yes | Django secret key |
| `ALLOWED_HOSTS` | Yes | Comma-separated hostnames, e.g. `news.example.com` |
| `CSRF_TRUSTED_ORIGINS` | Yes | Full origins for forms such as the admin login, e.g. `https://news.example.com` |
| `DEBUG` | No | `True` only for local development (default `False`) |
| `DEVELOPMENT_MODE` | No | `True` uses SQLite instead of `DATABASE_URL` |
| `SERVE_MEDIA` | No | Serve uploaded files from Django (default `True`; set `False` if media moves to object storage) |

In production the app expects to sit behind an HTTPS proxy (Coolify's Traefik). It trusts the proxy's `X-Forwarded-Proto` header and redirects HTTP to HTTPS.

## Tests

```bash
DEVELOPMENT_MODE=True DEBUG=True python manage.py test tests
```
