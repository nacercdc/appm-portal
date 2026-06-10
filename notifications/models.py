"""
notifications/models.py
-----------------------
Sprint 0 — AuditLog (immutable, append-only) and Notification skeleton.
"""
from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """
    Immutable, append-only audit record.
    save() raises IntegrityError on UPDATE.  No delete permission in admin.
    Satisfies NFR-AUD-001 and NFR-AUD-002.
    """
    class EventType(models.TextChoices):
        CREATE     = "CREATE",     "Created"
        UPDATE     = "UPDATE",     "Updated"
        DELETE     = "DELETE",     "Deleted"
        STATUS     = "STATUS",     "Status Change"
        LOGIN      = "LOGIN",      "Login"
        LOGOUT     = "LOGOUT",     "Logout"
        APPROVE    = "APPROVE",    "Approved"
        REJECT     = "REJECT",     "Rejected"
        UPLOAD     = "UPLOAD",     "Document Uploaded"
        DOWNLOAD   = "DOWNLOAD",   "Document Downloaded"
        INVITE     = "INVITE",     "Invite Sent"
        EXPORT     = "EXPORT",     "Export"

    event_type   = models.CharField(max_length=20, choices=EventType.choices)
    entity_type  = models.CharField(max_length=100, help_text="Model name, e.g. 'Inquiry'")
    entity_id    = models.CharField(max_length=50,  help_text="PK or reference of the object")
    entity_ref   = models.CharField(max_length=100, blank=True,
                                    help_text="Human-readable ref, e.g. 'INQ-2026-001'")
    user         = models.ForeignKey(settings.AUTH_USER_MODEL, null=True,
                                     on_delete=models.SET_NULL, related_name="audit_entries")
    ip_address   = models.GenericIPAddressField(null=True, blank=True)
    user_agent   = models.TextField(blank=True)
    old_value    = models.JSONField(null=True, blank=True)
    new_value    = models.JSONField(null=True, blank=True)
    notes        = models.TextField(blank=True)
    timestamp    = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-timestamp"]
        verbose_name = "Audit Log Entry"
        verbose_name_plural = "Audit Log"

    def __str__(self):
        return f"{self.timestamp:%Y-%m-%d %H:%M} | {self.event_type} | {self.entity_type} {self.entity_ref or self.entity_id}"

    def save(self, *args, **kwargs):
        if self.pk:
            raise PermissionError("AuditLog entries are immutable and cannot be updated.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("AuditLog entries cannot be deleted.")


class Notification(models.Model):
    """In-app notification for a user.  Also triggers email via Celery."""
    class Channel(models.TextChoices):
        IN_APP = "IN_APP", "In-App"
        EMAIL  = "EMAIL",  "Email"
        BOTH   = "BOTH",   "Both"

    recipient       = models.ForeignKey(settings.AUTH_USER_MODEL,
                                        on_delete=models.CASCADE, related_name="notifications")
    notification_type = models.CharField(max_length=100)
    subject         = models.CharField(max_length=255)
    message         = models.TextField()
    entity_type     = models.CharField(max_length=100, blank=True)
    entity_id       = models.CharField(max_length=50, blank=True)
    entity_ref      = models.CharField(max_length=100, blank=True)
    channel         = models.CharField(max_length=10, choices=Channel.choices, default=Channel.BOTH)
    is_read         = models.BooleanField(default=False)
    created_at      = models.DateTimeField(auto_now_add=True)
    read_at         = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Notification"

    def __str__(self):
        return f"{self.recipient} — {self.subject} ({'Read' if self.is_read else 'Unread'})"
