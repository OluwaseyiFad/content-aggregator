from django.core.management.base import BaseCommand, CommandError

from blog.models import RSSFeed
from blog.tasks import CONTENT_MODELS, cleanup_old_content, fetch_category


class Command(BaseCommand):
    help = 'Fetch all enabled RSS feeds once.'

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            '--cleanup', action='store_true', help='Also delete RSS content older than 30 days.',
        )

    def handle(self, *args, **options) -> None:
        for category in CONTENT_MODELS:
            added = fetch_category(category)
            self.stdout.write(f'{category}: {added} new articles')

        if options['cleanup']:
            self.stdout.write(f'Deleted {cleanup_old_content()} old articles.')

        active = RSSFeed.objects.filter(is_active=True)
        failed = active.exclude(fetch_error='').count()
        if failed and failed == active.count():
            raise CommandError('No enabled RSS feeds could be refreshed.')
        if failed:
            self.stderr.write(self.style.WARNING(f'{failed} RSS feeds could not be refreshed.'))
