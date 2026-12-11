"""Celery application: background jobs (indicator reports, DHIS2 exports, card revocation lists)."""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("nodaa")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
