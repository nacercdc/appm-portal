"""
notifications/admin.py
-----------------------
AuditLog: read-only in APPM back-office (APPM-R06). No add/change/delete.
Notification: visible in both sites with bulk mark-read/unread actions.
"""
from django.contrib import admin, messages
from django.utils import timezone

from appm.admin_sites import appm_admin, ms_portal
from .models import AuditLog, Notification


# ── AuditLog ─────────────────────────────────────────────────────

@admin.register(AuditLog, site=appm_admin)
class AuditLogAPPMAdmin(admin.ModelAdmin):
    list_display   = ("timestamp", "event_type", "entity_type", "entity_ref",
                      "user", "ip_address")
    list_filter    = ("event_type", "entity_type")
    search_fields  = ("entity_ref", "entity_id", "user__username", "notes")
    readonly_fields = [f.name for f in AuditLog._meta.fields]
    ordering       = ("-timestamp",)
    date_hierarchy = "timestamp"

    def has_view_permission(self, request, obj=None):   return True
    def has_add_permission(self, request):              return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False


# ── Notification — APPM back-office ──────────────────────────────

@admin.register(Notification, site=appm_admin)
class NotificationAPPMAdmin(admin.ModelAdmin):
    list_display   = ("recipient", "subject", "notification_type",
                      "channel", "is_read", "created_at")
    list_filter    = ("channel", "is_read", "notification_type")
    search_fields  = ("recipient__username", "subject")
    readonly_fields = ("created_at", "read_at")
    actions        = ["mark_read_action", "mark_unread_action"]

    @admin.action(description="✅ Mark selected notifications as read")
    def mark_read_action(self, request, queryset):
        updated = queryset.filter(is_read=False).update(
            is_read=True, read_at=timezone.now()
        )
        self.message_user(request, f"{updated} notification(s) marked as read.",
                          messages.SUCCESS)

    @admin.action(description="🔔 Mark selected notifications as unread")
    def mark_unread_action(self, request, queryset):
        updated = queryset.filter(is_read=True).update(is_read=False, read_at=None)
        self.message_user(request, f"{updated} notification(s) marked as unread.",
                          messages.SUCCESS)


# ── Notification — MS portal ──────────────────────────────────────

@admin.register(Notification, site=ms_portal)
class NotificationMSAdmin(admin.ModelAdmin):
    list_display   = ("subject", "notification_type", "is_read_badge", "created_at")
    list_filter    = ("is_read",)
    readonly_fields = [f.name for f in Notification._meta.fields]
    actions        = ["mark_read_action"]

    def get_queryset(self, request):
        return super().get_queryset(request).filter(recipient=request.user)

    def has_view_permission(self, request, obj=None):   return True
    def has_add_permission(self, request):              return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False

    @admin.display(description="Read")
    def is_read_badge(self, obj):
        from django.utils.html import format_html
        if obj.is_read:
            return format_html('<span style="color:#6c757d">✓ Read</span>')
        return format_html('<span style="color:#0d6efd;font-weight:bold">● Unread</span>')

    @admin.action(description="✅ Mark as read")
    def mark_read_action(self, request, queryset):
        updated = queryset.filter(
            recipient=request.user, is_read=False
        ).update(is_read=True, read_at=timezone.now())
        self.message_user(request, f"{updated} notification(s) marked as read.",
                          messages.SUCCESS)
