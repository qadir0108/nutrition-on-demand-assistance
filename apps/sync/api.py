from django.conf import settings
from django.db import IntegrityError, transaction
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .handlers import HANDLERS, Rejected
from .models import SyncBatch, SyncEvent


class EventIn(serializers.Serializer):
    event_id = serializers.UUIDField()
    type = serializers.ChoiceField(choices=sorted(HANDLERS))
    occurred_at = serializers.DateTimeField()
    payload = serializers.DictField()


class BatchIn(serializers.Serializer):
    device_id = serializers.CharField(max_length=64)
    app_version = serializers.CharField(max_length=32, required=False, default="")
    events = EventIn(many=True)

    def validate_events(self, value):
        if len(value) > settings.NODAA["MAX_SYNC_BATCH"]:
            raise serializers.ValidationError("batch too large")
        return value


class EventOut(serializers.Serializer):
    event_id = serializers.UUIDField()
    result = serializers.CharField()
    object_id = serializers.CharField(allow_blank=True)
    error = serializers.CharField(allow_blank=True)


class SyncBatchView(APIView):
    """Apply a batch of offline events in order. Each event commits or rolls back on its own,
    so one bad record never blocks the rest; replays of the same event_id are no-ops."""

    @extend_schema(request=BatchIn, responses={200: EventOut(many=True)})
    def post(self, request):
        ser = BatchIn(data=request.data)
        ser.is_valid(raise_exception=True)
        batch = SyncBatch.objects.create(
            device_id=ser.validated_data["device_id"],
            user=request.user,
            app_version=ser.validated_data["app_version"],
            received=len(ser.validated_data["events"]),
        )
        results = []
        events = sorted(ser.validated_data["events"], key=lambda e: e["occurred_at"])
        for ev in events:
            results.append(self._apply(request.user, batch, ev))
        for key in ("applied", "duplicate", "rejected"):
            count = sum(1 for r in results if r["result"] == key)
            setattr(batch, "duplicates" if key == "duplicate" else key, count)
        batch.save()
        return Response(EventOut(results, many=True).data, status=status.HTTP_200_OK)

    @staticmethod
    def _apply(user, batch, ev):
        def out(result, object_id="", error=""):
            return {
                "event_id": ev["event_id"],
                "result": result,
                "object_id": object_id,
                "error": error,
            }

        existing = SyncEvent.objects.filter(event_id=ev["event_id"]).first()
        if existing is not None:
            return out(SyncEvent.Result.DUPLICATE, existing.object_id)

        def ledger(result, object_id="", error=""):
            return SyncEvent.objects.create(
                event_id=ev["event_id"],
                batch=batch,
                type=ev["type"],
                occurred_at=ev["occurred_at"],
                result=result,
                object_id=object_id,
                error=error,
            )

        # The ledger row is written first, in the same savepoint as the change. A concurrent
        # upload of the same event then fails on the ledger primary key before or with its
        # change, and nothing is applied twice.
        try:
            with transaction.atomic():
                row = ledger(SyncEvent.Result.APPLIED)
                row.object_id = str(HANDLERS[ev["type"]](user, ev["event_id"], ev["payload"]))
                row.save(update_fields=["object_id"])
            return out(row.result, row.object_id)
        except Rejected as exc:
            error = str(exc)[:300]
        except IntegrityError as exc:
            if SyncEvent.objects.filter(event_id=ev["event_id"]).exists():
                return out(SyncEvent.Result.DUPLICATE)
            error = str(exc)[:300]
        try:
            with transaction.atomic():
                ledger(SyncEvent.Result.REJECTED, error=error)
        except IntegrityError:
            return out(SyncEvent.Result.DUPLICATE)
        return out(SyncEvent.Result.REJECTED, error=error)
