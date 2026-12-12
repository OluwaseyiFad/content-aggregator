from urllib.parse import urlsplit

from django.db import migrations, models


FEEDS = {
    'crypto': (
        "https://cointelegraph.com/rss",
        "https://bitcoinmagazine.com/.rss/full/",
        "https://cryptopotato.com/feed/",
        "https://crypto.news/feed/",
        "https://decrypt.co/feed",
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://thedefiant.io/feed/",
        "https://blockworks.co/feed/",
    ),
    'jobs': (
        "https://weworkremotely.com/categories/remote-back-end-programming-jobs.rss",
        "https://weworkremotely.com/categories/remote-full-stack-programming-jobs.rss",
        "https://weworkremotely.com/remote-jobs.rss",
        "https://techcrunch.com/category/startups/feed/",
        "https://news.crunchbase.com/feed/",
        "https://stackoverflow.blog/feed/",
        "https://www.jobbio.com/feed/",
        "https://blog.hired.com/feed/",
    ),
    'cybersecurity': (
        "https://feeds.feedburner.com/TheHackersNews",
        "https://www.darkreading.com/rss_simple.asp",
        "https://krebsonsecurity.com/feed/",
        "https://www.cyberscoop.com/feed/",
        "https://www.helpnetsecurity.com/feed/",
        "https://securityaffairs.co/feed",
        "https://securelist.com/feed/",
        "https://securityintelligence.com/feed/",
        "https://www.bleepingcomputer.com/feed/",
        "https://portswigger.net/daily-swig/rss",
        "https://www.recordedfuture.com/feed",
    ),
    'python': (
        "https://realpython.com/atom.xml?format=xml",
        "https://planetpython.org/rss20.xml",
        "https://blog.python.org/feeds/posts/default",
        "https://talkpython.fm/episodes/rss",
        "https://blog.jetbrains.com/pycharm/feed/",
        "https://devblogs.microsoft.com/python/feed/",
        "https://www.fullstackpython.com/feeds/all.atom.xml",
        "https://pythonbytes.fm/episodes/rss",
        "https://blog.miguelgrinberg.com/feed",
    ),
    'software_dev': (
        "https://news.ycombinator.com/rss",
        "https://feed.infoq.com/",
        "https://martinfowler.com/feed.atom",
        "https://sdtimes.com/feed/",
        "https://www.developer-tech.com/feed",
        "https://blog.codinghorror.com/rss/",
        "https://www.joelonsoftware.com/feed/",
        "https://dev.to/feed",
        "https://github.blog/feed/",
        "https://engineering.fb.com/feed/",
        "https://netflixtechblog.com/feed",
    ),
    'ui_ux': (
        "https://uxdesign.cc/feed",
        "https://uxplanet.org/feed",
        "https://www.smashingmagazine.com/feed/",
        "https://www.nngroup.com/feed/rss/",
        "https://usabilitygeek.com/feed/",
        "https://uxmastery.com/feed/",
        "https://www.invisionapp.com/inside-design/feed",
        "https://www.figma.com/blog/rss.xml",
        "https://alistapart.com/main/feed/",
        "https://css-tricks.com/feed/",
    ),
    'mobile_pc': (
        "https://www.androidcentral.com/feed",
        "https://9to5mac.com/feed/",
        "https://9to5google.com/feed/",
        "https://www.androidpolice.com/feed/",
        "https://www.xda-developers.com/feed/",
        "https://www.macrumors.com/macrumors.xml",
        "https://www.theverge.com/mobile/rss/index.xml",
        "https://www.pcworld.com/feed",
        "https://www.tomshardware.com/feeds/all",
    ),
    'general': (
        "https://techcrunch.com/feed/",
        "https://arstechnica.com/feed/",
        "https://www.wired.com/feed/rss/",
        "https://www.theverge.com/rss/index.xml",
        "https://thenextweb.com/feed/",
        "https://www.engadget.com/rss.xml",
        "https://gizmodo.com/rss",
        "https://www.techmeme.com/feed.xml",
        "https://mashable.com/feeds/rss/all",
    ),
    'ai': (
        "https://www.zdnet.com/topic/artificial-intelligence/rss.xml",
        "https://www.technologyreview.com/feed/",
        "https://syncedreview.com/category/ai/feed/",
        "https://www.kdnuggets.com/feed/rss2",
        "https://www.aitrends.com/feed/",
        "https://www.analyticsinsight.net/category/artificial-intelligence/feed/",
        "https://machinelearningmastery.com/feed/",
        "https://openai.com/blog/rss/",
        "https://blogs.nvidia.com/feed/",
        "https://ai.googleblog.com/feeds/posts/default",
        "https://aws.amazon.com/blogs/machine-learning/feed/",
        "https://www.marktechpost.com/feed/",
        "https://towardsdatascience.com/feed/",
        "https://www.sciencedaily.com/rss/computers_math/artificial_intelligence.xml",
        "https://www.nature.com/npjdigitalmed.rss",
        "https://blogs.nvidia.com/blog/category/healthcare/feed/",
    ),
}


def add_default_feeds(apps, schema_editor):
    feed_model = apps.get_model('blog', 'RSSFeed')
    feeds = feed_model.objects.using(schema_editor.connection.alias)
    for category, urls in FEEDS.items():
        for url in urls:
            feeds.get_or_create(
                url=url,
                defaults={
                    'category': category,
                    'name': urlsplit(url).hostname.removeprefix('www.'),
                },
            )


class Migration(migrations.Migration):
    dependencies = [('blog', '0006_add_index_guid_link')]

    operations = [
        migrations.AddField(
            model_name='rssfeed',
            name='last_attempted',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.RunPython(add_default_feeds, migrations.RunPython.noop),
    ]
