from django.contrib import admin

from .models import SyncBatch, SyncEvent


class SyncEventInline(admin.TabularInline):
    model = SyncEvent
    extra = 0
    readonly_fields = ("event_id", "type", "occurred_at", "result", "error", "object_id")


@admin.register(SyncBatch)
class SyncBatchAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "device_id",
        "user",
        "received",
        "applied",
        "duplicates",
        "rejected",
    )
    inlines = [SyncEventInline]
