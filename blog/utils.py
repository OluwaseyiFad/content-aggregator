from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator


validate_web_url = URLValidator(schemes=['http', 'https'])


def web_url(value: str) -> str:
    """Return a link we can put in a browser, or an empty string."""
    if not isinstance(value, str) or not 0 < len(value) <= 2000:
        return ''
    if any(ord(char) <= 32 for char in value):
        return ''
    try:
        validate_web_url(value)
        parts = urlsplit(value)
        if parts.username is None and parts.password is None and parts.port != 0:
            return value
    except (ValidationError, ValueError):
        pass
    return ''
