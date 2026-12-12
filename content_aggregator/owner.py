from django import forms
from django.conf import settings
from django.contrib.admin import AdminSite
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django_otp.admin import OTPAdminAuthenticationForm
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_totp.models import TOTPDevice


def can_manage_site(user) -> bool:
    """Check the same staff and second-factor requirements as the admin."""
    return (
        user.is_authenticated and user.is_active and user.is_staff
        and (not settings.ADMIN_REQUIRE_OTP or user.is_verified())
    )


def owner_access(request) -> dict[str, bool]:
    return {'owner_access': can_manage_site(request.user)}


class OwnerRequiredMixin:
    def dispatch(self, request, *args, **kwargs):
        if can_manage_site(request.user):
            return super().dispatch(request, *args, **kwargs)
        if request.user.is_authenticated and not request.user.is_staff:
            raise PermissionDenied
        return redirect_to_login(request.get_full_path())


class OwnerAuthenticationForm(OTPAdminAuthenticationForm):
    otp_device = forms.ChoiceField(label='Code type', choices=[
        ('app', 'Authenticator'), ('recovery', 'Recovery code'),
    ])
    otp_token = forms.CharField(
        label='Code', widget=forms.TextInput(attrs={'autocomplete': 'one-time-code'}),
    )

    def _chosen_device(self, user):
        method = self.cleaned_data.get('otp_device')
        devices = {'app': TOTPDevice, 'recovery': StaticDevice}
        device = devices.get(method)
        if device is not None:
            return device.objects.select_for_update().filter(user=user, confirmed=True).order_by('pk').first()
        return None

    def _update_form(self, user) -> None:
        # The login form already lists the code types and never echoes the password.
        pass


class OwnerAdminSite(AdminSite):
    @property
    def login_form(self):
        if settings.ADMIN_REQUIRE_OTP:
            return OwnerAuthenticationForm
        return AdminAuthenticationForm

    @property
    def login_template(self):
        if settings.ADMIN_REQUIRE_OTP:
            return 'admin/owner_login.html'
        return None

    def has_permission(self, request) -> bool:
        return can_manage_site(request.user)
