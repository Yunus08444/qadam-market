"""Celery app for background jobs (Telegram notifications).

Start a worker next to the web server:

    celery -A qadam worker --loglevel=info

Without CELERY_BROKER_URL tasks run right away in the web process,
so the project still works locally without Redis.
"""

import os

from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'qadam.settings')

app = Celery('qadam')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()
