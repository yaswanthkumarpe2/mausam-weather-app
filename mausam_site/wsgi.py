"""WSGI entry point. On Render, gunicorn runs `mausam_site.wsgi`."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'mausam_site.settings')

application = get_wsgi_application()
