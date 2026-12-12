from urllib.parse import urlsplit

from django import forms

from .models import RSSFeed
from .utils import web_url


class RSSFeedForm(forms.ModelForm):
    class Meta:
        model = RSSFeed
        fields = '__all__'

    def clean_url(self) -> str:
        url = web_url(self.cleaned_data['url'])
        if not url:
            raise forms.ValidationError('Enter an HTTP or HTTPS feed URL.')
        parts = urlsplit(url)
        if parts.port not in (None, 443 if parts.scheme == 'https' else 80):
            raise forms.ValidationError('Use the standard HTTP or HTTPS port.')
        return url
