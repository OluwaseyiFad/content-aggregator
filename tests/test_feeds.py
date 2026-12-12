from socket import AF_INET, SOCK_STREAM
from time import monotonic
from unittest.mock import Mock, patch

from django.test import SimpleTestCase, TestCase

from blog.feeds import FeedError, fetch_feed, public_addresses, read_body
from blog.models import GeneralContent, RSSFeed
from blog.tasks import fetch_category


RSS = b'''<?xml version="1.0"?>
<rss version="2.0"><channel>
  <title>Example News</title>
  <link>https://example.com/</link>
  <description>Test feed</description>
  <item><title>Latest Story</title><link>https://example.com/story</link><guid>story</guid>
  <description>A story with no image.</description></item>
</channel></rss>'''


class FeedDownloadTests(SimpleTestCase):
    @patch('blog.feeds.socket.getaddrinfo')
    def test_public_addresses_returns_checked_public_address(self, resolve):
        resolve.return_value = [(AF_INET, SOCK_STREAM, 6, '', ('1.1.1.1', 443))]
        self.assertEqual(public_addresses('example.com', 443), ['1.1.1.1'])

    @patch('blog.feeds.socket.getaddrinfo')
    def test_public_addresses_rejects_nonpublic_address(self, resolve):
        resolve.return_value = [(AF_INET, SOCK_STREAM, 6, '', ('192.168.1.20', 443))]
        with self.assertRaisesMessage(FeedError, 'public address'):
            public_addresses('example.com', 443)

    @patch('blog.feeds.public_addresses', return_value=['1.1.1.1'])
    @patch('blog.feeds.HTTPSConnectionPool')
    def test_fetch_feed_connects_to_checked_address_with_publisher_tls_name(self, pool, resolve):
        response = pool.return_value.request.return_value.__enter__.return_value
        response.status = 200
        response.headers = {}
        response.read1.side_effect = (RSS, b'')
        self.assertEqual(fetch_feed('https://example.com/feed'), (RSS, 'https://example.com/feed'))
        pool.assert_called_once_with(
            '1.1.1.1', 443, assert_hostname='example.com', server_hostname='example.com',
            cert_reqs='CERT_REQUIRED',
        )

    @patch('blog.feeds.fetch_response', side_effect=[(302, '/rss', b''), (200, '', RSS)])
    def test_fetch_feed_resolves_relative_redirect(self, fetch):
        self.assertEqual(fetch_feed('https://example.com/old'), (RSS, 'https://example.com/rss'))
        self.assertEqual([call.args[0] for call in fetch.call_args_list],
                         ['https://example.com/old', 'https://example.com/rss'])

    @patch('blog.feeds.MAX_FEED_BYTES', 8)
    def test_read_body_rejects_oversized_feed(self):
        response = Mock(headers={})
        response.read1.side_effect = (RSS, b'')
        with self.assertRaisesMessage(FeedError, 'download size limit'):
            read_body(response, monotonic() + 1)


class FeedRefreshTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        RSSFeed.objects.update(is_active=False)
        cls.source = RSSFeed.objects.create(
            name='Example News', url='https://example.com/feed', category='general',
        )

    @patch('blog.feeds.fetch_feed', return_value=(RSS, 'https://example.com/feed'))
    def test_fetch_category_imports_only_enabled_feeds_and_records_success(self, fetch):
        self.assertEqual(fetch_category('general'), 1)
        fetch.assert_called_once_with(self.source.url)
        self.source.refresh_from_db()
        self.assertIsNotNone(self.source.last_fetched)
        self.assertEqual(self.source.last_attempted, self.source.last_fetched)
        self.assertEqual(GeneralContent.objects.get().source_feed, self.source)

    @patch('blog.feeds.fetch_feed', return_value=(RSS, 'https://example.com/feed'))
    def test_fetch_category_skips_already_imported_story(self, fetch):
        fetch_category('general')
        self.assertEqual(fetch_category('general'), 0)

    @patch('blog.feeds.fetch_feed', side_effect=FeedError('Publisher unavailable'))
    def test_fetch_category_records_failure_with_no_last_success(self, fetch):
        self.assertEqual(fetch_category('general'), 0)
        self.source.refresh_from_db()
        self.assertEqual(self.source.fetch_error, 'Publisher unavailable')
        self.assertIsNotNone(self.source.last_attempted)
        self.assertIsNone(self.source.last_fetched)
