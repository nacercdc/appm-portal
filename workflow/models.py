"""
workflow/models.py
------------------
Generic WorkflowTask layer — cross-module pending action inbox.

A WorkflowTask tracks a single pending action (approval, review, sign-off,
confirmation) on any entity in the system.  Assignees see their open tasks
in the MS portal and APPM back-office dashboards.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class WorkflowTask(models.Model):

    class TaskType(models.TextChoices):
        APPROVE    = "APPROVE",    _("Approve")
        REVIEW     = "REVIEW",     _("Review")
        CONFIRM    = "CONFIRM",    _("Confirm")
        SIGN_OFF   = "SIGN_OFF",   _("Sign Off")
        ACKNOWLEDGE= "ACKNOWLEDGE",_("Acknowledge")
        SUBMIT     = "SUBMIT",     _("Submit")
        RESPOND    = "RESPOND",    _("Respond")

    class Status(models.TextChoices):
        PENDING   = "PENDING",   _("Pending")
        DONE      = "DONE",      _("Done")
        CANCELLED = "CANCELLED", _("Cancelled")
        OVERDUE   = "OVERDUE",   _("Overdue")

    class Priority(models.TextChoices):
        HIGH   = "HIGH",   _("High")
        MEDIUM = "MEDIUM", _("Medium")
        LOW    = "LOW",    _("Low")

    # What entity this task is about
    entity_type  = models.CharField(max_length=60, verbose_name=_("Entity Type"),
                                    help_text=_("e.g. ProcurementPlan, Order, Complaint"))
    entity_id    = models.CharField(max_length=30, verbose_name=_("Entity ID"),
                                    help_text=_("e.g. PLN-2026-0001"))
    entity_ref   = models.CharField(max_length=200, blank=True,
                                    verbose_name=_("Entity Reference"),
                                    help_text=_("Human-readable label for the entity"))

    task_type    = models.CharField(max_length=20, choices=TaskType.choices,
                                    verbose_name=_("Task Type"))
    title        = models.CharField(max_length=200, verbose_name=_("Title"))
    description  = models.TextField(blank=True, verbose_name=_("Description"))
    priority     = models.CharField(max_length=10, choices=Priority.choices,
                                    default=Priority.MEDIUM,
                                    verbose_name=_("Priority"))

    assignee     = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="workflow_tasks_assigned",
        verbose_name=_("Assignee"),
    )
    assignee_group = models.ForeignKey(
        "auth.Group", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="workflow_tasks",
        verbose_name=_("Assignee Group"),
        help_text=_("If set, any member of the group can action this task"),
    )
    created_by   = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="workflow_tasks_created",
        verbose_name=_("Created By"),
    )

    status       = models.CharField(max_length=20, choices=Status.choices,
                                    default=Status.PENDING,
                                    verbose_name=_("Status"))
    due_date     = models.DateField(null=True, blank=True,
                                    verbose_name=_("Due Date"))
    completed_at = models.DateTimeField(null=True, blank=True,
                                        verbose_name=_("Completed At"))
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="workflow_tasks_completed",
        verbose_name=_("Completed By"),
    )
    notes        = models.TextField(blank=True, verbose_name=_("Notes"))
    created_at   = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-priority", "due_date", "-created_at"]
        verbose_name = _("Workflow Task")
        verbose_name_plural = _("Workflow Tasks")
        indexes = [
            models.Index(fields=["entity_type", "entity_id"]),
            models.Index(fields=["assignee", "status"]),
            models.Index(fields=["assignee_group", "status"]),
        ]

    def __str__(self):
        return f"[{self.task_type}] {self.entity_id} — {self.title} ({self.status})"

    # ── Lifecycle helpers ────────────────────────────────────────

    def complete(self, user=None, notes=""):
        """Mark task as done."""
        self.status = self.Status.DONE
        self.completed_at = timezone.now()
        if user:
            self.completed_by = user
        if notes:
            self.notes = notes
        self.save(update_fields=["status", "completed_at", "completed_by",
                                  "notes", "updated_at"])

    def cancel(self, notes=""):
        """Cancel a pending task."""
        self.status = self.Status.CANCELLED
        if notes:
            self.notes = notes
        self.save(update_fields=["status", "notes", "updated_at"])

    @property
    def is_overdue(self):
        if self.due_date and self.status == self.Status.PENDING:
            return self.due_date < timezone.now().date()
        return False
