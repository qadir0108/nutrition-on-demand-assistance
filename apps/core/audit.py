from .middleware import request_id_var
from .models import AuditLog


def record(actor, action: str, obj, **detail) -> AuditLog:
    """Write one audit entry. Detail must never contain names, phone numbers or card secrets."""
    return AuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        object_type=obj._meta.label_lower,
        object_id=str(obj.pk),
        request_id=request_id_var.get(),
        detail=detail,
    )
