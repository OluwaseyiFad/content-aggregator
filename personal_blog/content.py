from io import BytesIO
from uuid import uuid4

import nh3
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageOps, UnidentifiedImageError


POST_HTML = nh3.Cleaner(
    tags={
        'a', 'b', 'blockquote', 'br', 'caption', 'code', 'dd', 'div', 'dl', 'dt', 'em',
        'figcaption', 'figure', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'hr', 'i', 'img',
        'li', 'ol', 'p', 'pre', 's', 'span', 'strong', 'sub', 'sup', 'table', 'tbody',
        'td', 'th', 'thead', 'tr', 'u', 'ul',
    },
    clean_content_tags={'script', 'style', 'iframe', 'object', 'embed'},
    attributes={
        'a': {'href', 'title'}, 'img': {'src', 'alt', 'width', 'height'},
        'code': {'class'}, 'pre': {'class'}, 'td': {'colspan', 'rowspan'},
        'th': {'colspan', 'rowspan', 'scope'},
    },
    url_schemes={'https', 'http', 'mailto'},
)
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_IMAGE_PIXELS = 16_000_000
IMAGE_FORMATS = {'JPEG', 'PNG', 'WEBP', 'GIF', 'AVIF'}


def clean_post_html(value: str) -> str:
    """Clean rich text before saving or displaying it."""
    return POST_HTML.clean(value)


def clean_image(upload) -> SimpleUploadedFile:
    """Read a bounded raster upload and save a fresh copy without metadata."""
    if upload.size > MAX_IMAGE_BYTES:
        raise ValidationError('Choose an image under 8 MB.')
    try:
        with Image.open(upload) as original:
            if original.format not in IMAGE_FORMATS:
                raise ValidationError('Choose a JPEG, PNG, WebP, GIF or AVIF image.')
            if original.width * original.height > MAX_IMAGE_PIXELS:
                raise ValidationError('Choose an image under 16 megapixels.')
            image = ImageOps.exif_transpose(original)
            image = image.convert('RGBA' if image.has_transparency_data else 'RGB')
            image.info.clear()
            output = BytesIO()
            image.save(output, format='WEBP', quality=88)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise ValidationError('Choose a valid image file.') from exc
    return SimpleUploadedFile(f'{uuid4().hex}.webp', output.getvalue(), content_type='image/webp')
