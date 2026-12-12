from pathlib import PurePosixPath
from urllib.parse import quote, urlsplit

from django.conf import settings
from django.http import Http404, HttpResponse, HttpResponseNotFound
from django.shortcuts import redirect
from django.views.decorators.http import require_safe
from django.views.static import serve


MAX_UPLOAD_REQUEST_BYTES = 24 * 1024 * 1024
IMAGE_TYPES = {
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.png': 'image/png',
    '.webp': 'image/webp',
    '.gif': 'image/gif',
    '.avif': 'image/avif',
}


def on_media_host(request) -> bool:
    return bool(
        settings.MEDIA_ORIGIN and request.get_host().lower() == urlsplit(settings.MEDIA_ORIGIN).netloc
    )


class MediaHostMiddleware:
    def __init__(self, get_response) -> None:
        self.get_response = get_response

    def __call__(self, request):
        if on_media_host(request) and not request.path_info.startswith('/media/'):
            return HttpResponseNotFound()
        if request.content_type == 'multipart/form-data':
            try:
                length = int(request.META.get('CONTENT_LENGTH') or 0)
            except ValueError:
                return HttpResponse('Invalid content length.', status=400)
            if length > MAX_UPLOAD_REQUEST_BYTES:
                return HttpResponse('Upload is too large.', status=413)
        return self.get_response(request)


@require_safe
def serve_image(request, path: str):
    """Serve raster images with a fixed content type, including legacy uploads."""
    content_type = IMAGE_TYPES.get(PurePosixPath(path).suffix.lower())
    if not content_type:
        raise Http404
    if settings.MEDIA_ORIGIN and not on_media_host(request):
        return redirect(f'{settings.MEDIA_URL}{quote(path)}')

    response = serve(request, path, document_root=settings.MEDIA_ROOT)
    response['Content-Type'] = content_type
    response['Content-Security-Policy'] = "default-src 'none'; sandbox"
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cross-Origin-Resource-Policy'] = 'cross-origin'
    return response
