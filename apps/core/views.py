from django.db import connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET


@require_GET
def healthz(request):
    """Liveness probe: the process is up."""
    return JsonResponse({"status": "ok"})


@require_GET
def readyz(request):
    """Readiness probe: the database answers."""
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
    except Exception:  # noqa: BLE001 - any DB error means not ready
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ready"})
