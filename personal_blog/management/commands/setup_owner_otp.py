from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django_otp.plugins.otp_totp.models import TOTPDevice


class Command(BaseCommand):
    help = 'Create an authenticator device for an active staff account.'

    def add_arguments(self, parser) -> None:
        parser.add_argument('username')

    def handle(self, *args, **options) -> None:
        user = get_user_model().objects.filter(
            username=options['username'], is_active=True, is_staff=True,
        ).first()
        if user is None:
            raise CommandError('Active staff account not found.')

        device, created = TOTPDevice.objects.get_or_create(user=user, name='Authenticator')
        if not created:
            raise CommandError('An authenticator already exists. Use a recovery code or manage devices in admin.')
        self.stdout.write('Import this setup URI into your authenticator. Keep it private.')
        self.stdout.write(device.config_url)
