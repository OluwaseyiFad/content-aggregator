from django.contrib.admin.apps import AdminConfig


class OwnerAdminConfig(AdminConfig):
    default_site = 'content_aggregator.owner.OwnerAdminSite'
