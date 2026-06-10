"""
notifications/admin.py
-----------------------
AuditLog: read-only in APPM back-office (APPM-R06). No add/change/delete.
Notification: visible in both sites.
"""
from django.contrib import admin
from appm.admin_sites import appm_admin, ms_portal
from .models import AuditLog, Notification


#@appm_admin.register(AuditLog)
@admin.register(AuditLog, site=appm_admin)
class AuditLogAPPMAdmin(admin.ModelAdmin):
    list_display  = ("timestamp", "event_type", "entity_type", "entity_ref", "user", "ip_address")
    list_filter   = ("event_type", "entity_type")
    search_fields = ("entity_ref", "entity_id", "user__username", "notes")
    readonly_fields = [f.name for f in AuditLog._meta.fields]
    ordering      = ("-timestamp",)
    date_hierarchy = "timestamp"

    def has_view_permission(self, request, obj=None):  return True
    def has_add_permission(self, request):             return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False


#@appm_admin.register(Notification)
@admin.register(Notification, site=appm_admin)
class NotificationAPPMAdmin(admin.ModelAdmin):
    list_display  = ("recipient", "subject", "notification_type", "channel", "is_read", "created_at")
    list_filter   = ("channel", "is_read", "notification_type")
    search_fields = ("recipient__username", "subject")
    readonly_fields = ("created_at", "read_at")


#@ms_portal.register(Notification)
@admin.register(Notification, site=ms_portal)
class NotificationMSAdmin(admin.ModelAdmin):
    list_display  = ("subject", "notification_type", "is_read", "created_at")
    list_filter   = ("is_read",)
    readonly_fields = [f.name for f in Notification._meta.fields]

    def get_queryset(self, request):
        return super().get_queryset(request).filter(recipient=request.user)

    def has_view_permission(self, request, obj=None):  return True
    def has_add_permission(self, request):             return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
