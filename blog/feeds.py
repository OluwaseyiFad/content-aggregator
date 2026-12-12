import ipaddress
import logging
import socket
from datetime import datetime, timezone as utc_timezone
from html import unescape
from io import BytesIO
from time import monotonic
from urllib.parse import urljoin, urlsplit

import feedparser
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.html import strip_tags
from urllib3 import HTTPConnectionPool, HTTPSConnectionPool, Timeout
from urllib3.exceptions import HTTPError

from .models import RSSFeed
from .utils import web_url


logger = logging.getLogger(__name__)
MAX_FEED_BYTES = 2 * 1024 * 1024
FEED_TIMEOUT = 15
REDIRECT_STATUSES = {301, 302, 303, 307, 308}


class FeedError(Exception):
    pass


def public_addresses(hostname: str, port: int) -> list[str]:
    """Resolve once and reject a feed with any non-public DNS answer."""
    try:
        addresses = dict.fromkeys(
            result[4][0] for result in socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
        )
    except OSError as exc:
        raise FeedError('Could not resolve the feed host') from exc

    for address in addresses:
        ip = ipaddress.ip_address(address)
        if isinstance(ip, ipaddress.IPv6Address):
            if ip.scope_id or ip.sixtofour or ip.teredo:
                raise FeedError('Feed host has an unsupported network address')
            ip = ip.ipv4_mapped or ip
        if not ip.is_global or ip.is_multicast:
            raise FeedError('Feed host must resolve to a public address')
    if not addresses:
        raise FeedError('Could not resolve the feed host')
    return list(addresses)


def read_body(response, deadline: float) -> bytes:
    """Read a bounded response from a publisher."""
    if response.headers.get('Content-Encoding', 'identity').lower() != 'identity':
        raise FeedError('Feed returned an unsupported content encoding')

    body = bytearray()
    while monotonic() < deadline:
        chunk = response.read1(65536, decode_content=False)
        if not chunk:
            return bytes(body)
        body.extend(chunk)
        if len(body) > MAX_FEED_BYTES:
            raise FeedError('Feed exceeds the download size limit')
    raise FeedError('Feed download timed out')


def fetch_response(url: str, deadline: float) -> tuple[int, str, bytes]:
    """Connect to a checked address while keeping the original Host and TLS name."""
    if not web_url(url):
        raise FeedError('Feed must have a valid HTTP or HTTPS URL')
    parts = urlsplit(url)
    https = parts.scheme == 'https'
    port = 443 if https else 80
    if parts.port not in (None, port):
        raise FeedError('Feed must use the standard HTTP or HTTPS port')

    target = (parts.path or '/') + (f'?{parts.query}' if parts.query else '')
    hostname = parts.hostname.encode('idna').decode('ascii')
    host = f'[{hostname}]' if ':' in hostname else hostname
    headers = {'Host': host, 'Accept-Encoding': 'identity', 'User-Agent': 'superBlog RSS Reader'}
    for address in public_addresses(hostname, port):
        remaining = deadline - monotonic()
        if remaining <= 0:
            break
        pool = (
            HTTPSConnectionPool(address, port, server_hostname=hostname, assert_hostname=hostname,
                                cert_reqs='CERT_REQUIRED')
            if https else HTTPConnectionPool(address, port)
        )
        try:
            with pool.request('GET', target, headers=headers, redirect=False, retries=False,
                              preload_content=False, timeout=Timeout(total=remaining, connect=3, read=4)) as response:
                location = response.headers.get('Location', '')
                body = read_body(response, deadline) if response.status == 200 else b''
                return response.status, location, body
        except (HTTPError, OSError):
            continue
        finally:
            pool.close()
    raise FeedError('Could not download the feed')


def fetch_feed(url: str) -> tuple[bytes, str]:
    """Download a feed, checking each redirect before connecting."""
    deadline = monotonic() + FEED_TIMEOUT
    for _ in range(4):
        status, location, body = fetch_response(url, deadline)
        if status == 200:
            return body, url
        if status not in REDIRECT_STATUSES or not location:
            raise FeedError(f'Feed returned HTTP {status}')
        next_url = urljoin(url, location)
        if urlsplit(url).scheme == 'https' and urlsplit(next_url).scheme != 'https':
            raise FeedError('Feed redirected from HTTPS to an insecure URL')
        url = next_url
    raise FeedError('Feed returned too many redirects')


def feed_text(value: str) -> str:
    return unescape(strip_tags(value)).replace(chr(0), '').strip()


def save_entries(feed, source: RSSFeed, content_model, base_url: str) -> int:
    """Save up to three new items, including those without images."""
    added = 0
    publisher = feed_text(feed.feed.get('title', source.name))[:255] or source.name
    for item in feed.entries[:200]:
        article_url = item.get('link') or item.get('url')
        if not article_url:
            continue
        try:
            link = web_url(urljoin(base_url, article_url))
        except ValueError:
            continue
        title = feed_text(item.get('title', item.get('name', '')))[:200]
        if not link or not title:
            continue
        guid = item.get('id', item.get('guid', '')).replace(chr(0), '')[:1000]
        duplicate = Q(link=link)
        if guid:
            duplicate |= Q(guid=guid) & (Q(source_feed=source) | Q(source_feed__isnull=True))
        if content_model.objects.filter(duplicate).exists():
            continue
        date = item.get('published_parsed') or item.get('updated_parsed')
        published_at = datetime(*date[:6], tzinfo=utc_timezone.utc) if date else timezone.now()
        content_model.objects.create(
            title=title,
            description=feed_text(item.get('description', item.get('summary', '')))[:4000],
            pub_date=published_at,
            link=link,
            content_name=publisher,
            guid=guid,
            source_feed=source,
        )
        added += 1
        if added == 3:
            break
    return added


def refresh_feed(source: RSSFeed, content_model) -> int:
    """Update the feed status and save its latest articles."""
    try:
        body, url = fetch_feed(source.url)
        feed = feedparser.parse(BytesIO(body), response_headers={'content-location': url})
        if not feed.version and not feed.entries:
            raise FeedError('Publisher did not return an RSS or Atom feed')
    except (FeedError, ValueError) as exc:
        RSSFeed.objects.filter(pk=source.pk, url=source.url).update(
            last_attempted=timezone.now(), fetch_error=str(exc)[:250],
        )
        logger.warning('Skipping RSS feed %s (%s)', source.name, exc)
        return 0

    with transaction.atomic():
        current = RSSFeed.objects.select_for_update().filter(
            pk=source.pk, url=source.url, category=source.category, is_active=True,
        ).first()
        if current is None:
            return 0
        added = save_entries(feed, current, content_model, url)
        now = timezone.now()
        current.last_attempted = current.last_fetched = now
        current.fetch_error = ''
        current.save(update_fields=['last_attempted', 'last_fetched', 'fetch_error'])
    return added
