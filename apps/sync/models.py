"""Offline-first sync: devices queue events while disconnected and upload them in batches."""

from django.conf import settings
from django.db import models

from apps.core.models import BaseModel


class SyncBatch(BaseModel):
    device_id = models.CharField(max_length=64, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    app_version = models.CharField(max_length=32, blank=True)
    received = models.PositiveIntegerField(default=0)
    applied = models.PositiveIntegerField(default=0)
    duplicates = models.PositiveIntegerField(default=0)
    rejected = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name_plural = "sync batches"

    def __str__(self) -> str:
        return f"{self.device_id} {self.created_at:%Y-%m-%d %H:%M}"


class SyncEvent(models.Model):
    """One client event. event_id is generated on the device and makes replays idempotent."""

    class Result(models.TextChoices):
        APPLIED = "applied"
        DUPLICATE = "duplicate"
        REJECTED = "rejected"

    event_id = models.UUIDField(primary_key=True)
    batch = models.ForeignKey(SyncBatch, on_delete=models.CASCADE, related_name="events")
    type = models.CharField(max_length=40)
    occurred_at = models.DateTimeField()
    result = models.CharField(max_length=10, choices=Result.choices)
    error = models.CharField(max_length=300, blank=True)
    object_id = models.CharField(max_length=64, blank=True)

    def __str__(self) -> str:
        return f"{self.type} {self.event_id} {self.result}"
