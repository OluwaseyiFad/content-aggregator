"""Fetch every RSS feed once, without Celery.

Production runs this on a schedule (e.g. a Coolify scheduled task every
12 hours) instead of keeping a Celery worker, Celery Beat and Redis running.
The Celery tasks in blog/tasks.py still work as before for local use.

    python manage.py fetch_feeds            # fetch all feeds
    python manage.py fetch_feeds --cleanup  # also delete items older than 30 days
"""
import socket

from django.core.management.base import BaseCommand

from blog import tasks

FETCHERS = [
    tasks.fetch_general_content,
    tasks.fetch_ai_content,
    tasks.fetch_crypto_content,
    tasks.fetch_cyber_content,
    tasks.fetch_sd_content,
    tasks.fetch_mobile_pc_content,
    tasks.fetch_medical_news,
    tasks.fetch_python_content,
    tasks.fetch_ui_ux_content,
    tasks.fetch_ai_medical_imaging,
    tasks.fetch_tech_jobs,
]


class Command(BaseCommand):
    help = "Fetch all RSS feeds once (replaces Celery Beat in production)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--cleanup",
            action="store_true",
            help="Also delete RSS content older than 30 days.",
        )

    def handle(self, *args, **options):
        socket.setdefaulttimeout(20)  # a hanging feed must not hold the job open
        failed = []
        for fetch in FETCHERS:
            name = fetch.__name__
            self.stdout.write(f"→ {name}")
            try:
                fetch()  # calling a Celery task directly runs it in-process
            except Exception as exc:  # one bad feed group must not stop the rest
                failed.append(name)
                self.stderr.write(self.style.ERROR(f"  {name} failed: {exc}"))

        if options["cleanup"]:
            tasks.cleanup_old_content()

        if failed:
            self.stderr.write(self.style.WARNING(f"Finished with {len(failed)} failed group(s): {', '.join(failed)}"))
        else:
            self.stdout.write(self.style.SUCCESS("All feed groups fetched."))
