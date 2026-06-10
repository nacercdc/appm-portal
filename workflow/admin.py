"""
workflow/admin.py
-----------------
WorkflowTask admin for APPM back-office and MS portal.

APPM: full view of all tasks; bulk complete/cancel actions.
MS portal: filtered to tasks assigned to request.user or their groups.
"""
from django.contrib import admin, messages
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from appm.admin_sites import appm_admin, ms_portal
from .models import WorkflowTask


class WorkflowTaskBaseAdmin(admin.ModelAdmin):
    list_display  = ("entity_id", "entity_type", "task_type", "title",
                     "assignee", "priority", "status", "due_date",
                     "is_overdue_display", "created_at")
    list_filter   = ("status", "task_type", "priority")
    search_fields = ("entity_id", "entity_ref", "title", "assignee__username")
    readonly_fields = ("created_at", "updated_at", "completed_at", "completed_by")

    @admin.display(description="Overdue?", boolean=True)
    def is_overdue_display(self, obj):
        return obj.is_overdue


@admin.register(WorkflowTask, site=appm_admin)
class WorkflowTaskAPPMAdmin(WorkflowTaskBaseAdmin):
    actions = ["complete_action", "cancel_action"]
    fieldsets = (
        (None, {"fields": ("entity_type", "entity_id", "entity_ref",
                           "task_type", "title", "description",
                           "priority", "status", "due_date", "notes")}),
        (_("Assignment"), {"fields": ("assignee", "assignee_group", "created_by")}),
        (_("Completion"), {"fields": ("completed_at", "completed_by")}),
        (_("Timestamps"), {"fields": ("created_at", "updated_at"),
                           "classes": ("collapse",)}),
    )

    @admin.action(description="✅ Mark selected tasks as done")
    def complete_action(self, request, queryset):
        done = 0
        for task in queryset.filter(status=WorkflowTask.Status.PENDING):
            task.complete(user=request.user)
            done += 1
        self.message_user(request, f"{done} task(s) marked done.", messages.SUCCESS)

    @admin.action(description="🚫 Cancel selected tasks")
    def cancel_action(self, request, queryset):
        done = 0
        for task in queryset.filter(status=WorkflowTask.Status.PENDING):
            task.cancel()
            done += 1
        self.message_user(request, f"{done} task(s) cancelled.", messages.WARNING)


@admin.register(WorkflowTask, site=ms_portal)
class WorkflowTaskMSAdmin(WorkflowTaskBaseAdmin):
    actions = ["complete_action"]

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        # Show tasks assigned to the user directly OR to any of their groups
        user_group_ids = request.user.groups.values_list("id", flat=True)
        return qs.filter(
            models.Q(assignee=request.user) |
            models.Q(assignee_group__in=user_group_ids)
        ).distinct()

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="✅ Mark selected tasks as done")
    def complete_action(self, request, queryset):
        done = 0
        for task in queryset.filter(status=WorkflowTask.Status.PENDING):
            task.complete(user=request.user)
            done += 1
        self.message_user(request, f"{done} task(s) marked done.", messages.SUCCESS)



