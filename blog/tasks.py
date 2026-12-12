import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from . import models
from .feeds import refresh_feed


logger = logging.getLogger(__name__)
CONTENT_MODELS = {
    'general': models.GeneralContent,
    'ai': models.AIContent,
    'crypto': models.CryptoContent,
    'cybersecurity': models.CyberSecurityContent,
    'software_dev': models.SoftwareDevelopmentContent,
    'mobile_pc': models.MobilePcContent,
    'python': models.PythonContent,
    'ui_ux': models.UiUxContent,
    'jobs': models.JobUpdatesContent,
    'medical_news': models.MedicalNewsContent,
    'ai_medical_imaging': models.AIMedicalImagingContent,
}


def fetch_category(category: str) -> int:
    """Refresh the enabled feeds in one category."""
    content_model = CONTENT_MODELS[category]
    feeds = models.RSSFeed.objects.filter(category=category, is_active=True)
    return sum(refresh_feed(feed, content_model) for feed in feeds.iterator())


@shared_task
def fetch_general_content() -> int:
    return fetch_category('general')


@shared_task
def fetch_ai_content() -> int:
    return fetch_category('ai')


@shared_task
def fetch_crypto_content() -> int:
    return fetch_category('crypto')


@shared_task
def fetch_cyber_content() -> int:
    return fetch_category('cybersecurity')


@shared_task
def fetch_sd_content() -> int:
    return fetch_category('software_dev')


@shared_task
def fetch_mobile_pc_content() -> int:
    return fetch_category('mobile_pc')


@shared_task
def fetch_python_content() -> int:
    return fetch_category('python')


@shared_task
def fetch_ui_ux_content() -> int:
    return fetch_category('ui_ux')


@shared_task
def fetch_tech_jobs() -> int:
    return fetch_category('jobs')


@shared_task
def cleanup_old_content() -> int:
    """Delete RSS content older than 30 days."""
    cutoff = timezone.now() - timedelta(days=30)
    total_deleted = 0
    for model in CONTENT_MODELS.values():
        deleted, _ = model.objects.filter(pub_date__lt=cutoff).delete()
        total_deleted += deleted
    logger.info('Deleted %s old RSS articles', total_deleted)
    return total_deleted
