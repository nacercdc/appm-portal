"""
notifications/audit.py
-----------------------
Convenience function to create an AuditLog entry from any view or model.
Usage:
    from notifications.audit import log_event
    log_event(request, "STATUS", "Inquiry", inquiry.pk, inquiry.reference,
              old_value={"status": old}, new_value={"status": new})
"""
from __future__ import annotations
from typing import Any


def log_event(
    request,
    event_type: str,
    entity_type: str,
    entity_id: Any,
    entity_ref: str = "",
    old_value: dict | None = None,
    new_value: dict | None = None,
    notes: str = "",
    user=None,
) -> None:
    """
    Write an immutable AuditLog entry.
    Import is deferred to avoid circular imports at module load time.
    """
    from .models import AuditLog

    ip = None
    ua = ""
    if request is not None:
        x_forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
        ip = x_forwarded.split(",")[0].strip() if x_forwarded else request.META.get("REMOTE_ADDR")
        ua = request.META.get("HTTP_USER_AGENT", "")
        if user is None:
            user = request.user if request.user.is_authenticated else None

    AuditLog.objects.create(
        event_type=event_type,
        entity_type=entity_type,
        entity_id=str(entity_id),
        entity_ref=entity_ref,
        user=user,
        ip_address=ip,
        user_agent=ua,
        old_value=old_value,
        new_value=new_value,
        notes=notes,
    )
