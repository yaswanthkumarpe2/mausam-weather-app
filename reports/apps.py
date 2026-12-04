from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _ensure_admin(sender, **kwargs):
    from .admin_account import ensure_admin_account

    ensure_admin_account()


class ReportsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'reports'
    verbose_name = 'Community reports'

    def ready(self):
        # After each `migrate`, make the admin account from environment variables
        # (see admin_account.py). Connected to this app only, so it runs once.
        post_migrate.connect(_ensure_admin, sender=self)
