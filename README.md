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

The included `Dockerfile` builds a small production image that runs on any server with Docker or any container platform (Fly.io, Render, Railway and similar):

- static files are collected at build time and served by WhiteNoise
- migrations run when the container starts
- gunicorn serves the app on port **8000** with one threaded worker, which keeps memory use around 80 MB

A minimal production setup:

1. **Database:** create a PostgreSQL database and set `DATABASE_URL`.
2. **App:** build the Dockerfile, expose port 8000, and set the environment variables below. Put it behind your platform's HTTPS proxy or load balancer.
3. **Uploads:** mount persistent storage at `/app/media` so uploaded images survive redeploys, or set `SERVE_MEDIA=False` and serve media from object storage.
4. **Feed refresh:** schedule `python manage.py fetch_feeds` every 12 hours with your platform's cron or scheduled jobs, run inside the app container.
5. **Cleanup:** optionally schedule `python manage.py fetch_feeds --cleanup` once a week to delete articles older than 30 days.
6. **Owner account:** run `python manage.py createsuperuser` once inside the container, then sign in at `/admin/`.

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

In production the app expects to sit behind an HTTPS proxy. It trusts the proxy's `X-Forwarded-Proto` header and redirects HTTP to HTTPS, so make sure your proxy sets that header.

## Tests

```bash
DEVELOPMENT_MODE=True DEBUG=True python manage.py test tests
```
