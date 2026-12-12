from django.urls import reverse
from django.views.generic import ListView, TemplateView

from content_aggregator.owner import OwnerRequiredMixin
from personal_blog.models import BlogPost
from . import models
from .tasks import CONTENT_MODELS


TOPICS = (
    ('homepage', 'Latest'),
    ('ai-page', 'Artificial Intelligence'),
    ('cyber-security-page', 'Cyber Security'),
    ('software-development-page', 'Software Development'),
    ('python-page', 'Python'),
    ('ui-ux-page', 'UI & UX'),
    ('mobile-pc-page', 'Mobile & PC'),
    ('crypto-page', 'Crypto'),
    ('job-updates-page', 'Job Updates'),
)


class HomePageView(ListView):
    template_name = 'index.html'
    model = models.GeneralContent
    paginate_by = 20
    context_object_name = 'contents'
    topic_name = 'Tech News'
    topic_slug = 'homepage'

    def get_queryset(self):
        return self.model.objects.order_by('-pub_date', '-pk')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['topics'] = [
            (reverse(f'blog:{slug}'), name, slug == self.topic_slug) for slug, name in TOPICS
        ]
        context['topic_name'] = self.topic_name
        context['is_latest'] = self.topic_slug == 'homepage'
        return context


class JobUpdatesPageView(HomePageView):
    template_name = 'jobupdatespage.html'
    model = models.JobUpdatesContent
    topic_name = 'Job Updates'
    topic_slug = 'job-updates-page'


class PythonPageView(HomePageView):
    template_name = 'pythonpage.html'
    model = models.PythonContent
    topic_name = 'Python'
    topic_slug = 'python-page'


class CyberSecurityPageView(HomePageView):
    template_name = 'cybersecuritypage.html'
    model = models.CyberSecurityContent
    topic_name = 'Cyber Security'
    topic_slug = 'cyber-security-page'


class SoftwareDevelopmentPageView(HomePageView):
    template_name = 'softwaredevelopmentpage.html'
    model = models.SoftwareDevelopmentContent
    topic_name = 'Software Development'
    topic_slug = 'software-development-page'


class UiUxPageView(HomePageView):
    template_name = 'ui_uxpage.html'
    model = models.UiUxContent
    topic_name = 'UI & UX'
    topic_slug = 'ui-ux-page'


class MobilePcPageView(HomePageView):
    template_name = 'mobile-pcpage.html'
    model = models.MobilePcContent
    topic_name = 'Mobile & PC'
    topic_slug = 'mobile-pc-page'


class CryptoPageView(HomePageView):
    template_name = 'cryptopage.html'
    model = models.CryptoContent
    topic_name = 'Crypto'
    topic_slug = 'crypto-page'


class AIPageView(HomePageView):
    template_name = 'aipage.html'
    model = models.AIContent
    topic_name = 'Artificial Intelligence'
    topic_slug = 'ai-page'


class AdminDashboardView(OwnerRequiredMixin, TemplateView):
    template_name = 'admin_dashboard/index.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        feeds = models.RSSFeed.objects.all()
        posts = BlogPost.objects.all()
        if not self.request.user.is_superuser:
            posts = posts.filter(author=self.request.user)
        context.update(
            rss_feeds=feeds,
            active_feeds=feeds.filter(is_active=True).count(),
            failed_feeds=feeds.filter(is_active=True).exclude(fetch_error='').count(),
            last_success=feeds.filter(is_active=True, last_fetched__isnull=False)
                              .order_by('-last_fetched').values_list('last_fetched', flat=True).first(),
            total_rss_content=sum(model.objects.count() for model in CONTENT_MODELS.values()),
            recent_blog_posts=posts.order_by('-created_at')[:5],
        )
        return context
