"""
complaints/models.py
--------------------
M11 — Complaints & Case Management (Sprint 5)

Models:
  Complaint : MS submits a complaint against an order or shipment
  CaseNote  : immutable notes/updates appended to a complaint (audit trail)

FSM (Complaint.status):
  OPEN → UNDER_INVESTIGATION → RESOLVED
                             → CLOSED
  OPEN/UNDER_INVESTIGATION   → ESCALATED → RESOLVED / CLOSED

Business rules enforced here:
  BR-WF011-04  CaseNote is immutable once created

Business rules enforced at admin/view layer:
  BR-WF011-01  Only MS users may open a complaint
  BR-WF011-02  Complaint must reference an Order
  BR-WF011-03  Only appm_cs may investigate / resolve / close
  BR-WF011-05  RESOLVED complaint requires resolution_notes

References: WF-011, FR-M11-001/002/003
"""
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_fsm import FSMField, transition


class Complaint(models.Model):

    class Status(models.TextChoices):
        OPEN                = "OPEN",                _("Open")
        UNDER_INVESTIGATION = "UNDER_INVESTIGATION", _("Under Investigation")
        ESCALATED           = "ESCALATED",           _("Escalated")
        RESOLVED            = "RESOLVED",            _("Resolved")
        CLOSED              = "CLOSED",              _("Closed")

    class ComplaintType(models.TextChoices):
        QUALITY       = "QUALITY",       _("Product Quality")
        QUANTITY      = "QUANTITY",      _("Quantity Discrepancy")
        DELIVERY      = "DELIVERY",      _("Delivery / Logistics")
        DOCUMENTATION = "DOCUMENTATION", _("Documentation")
        PRICING       = "PRICING",       _("Pricing / Invoicing")
        OTHER         = "OTHER",         _("Other")

    class Priority(models.TextChoices):
        LOW      = "LOW",      _("Low")
        MEDIUM   = "MEDIUM",   _("Medium")
        HIGH     = "HIGH",     _("High")
        CRITICAL = "CRITICAL", _("Critical")

    complaint_id    = models.CharField(max_length=20, unique=True, editable=False,
                                       help_text="Auto-generated (e.g. CMP-2026-0001)")
    order           = models.ForeignKey("orders.Order", on_delete=models.PROTECT,
                                        related_name="complaints",
                                        help_text="Order this complaint relates to (BR-WF011-02)")
    member_state    = models.ForeignKey("members.MemberState", on_delete=models.PROTECT,
                                        related_name="complaints")

    complaint_type  = models.CharField(max_length=15, choices=ComplaintType.choices,
                                       default=ComplaintType.OTHER)
    priority        = models.CharField(max_length=8, choices=Priority.choices,
                                       default=Priority.MEDIUM)
    title           = models.CharField(max_length=300)
    description     = models.TextField()

    submitted_by    = models.ForeignKey("members.User", null=True, on_delete=models.SET_NULL,
                                        related_name="complaints_submitted",
                                        help_text="MS user who raised the complaint (BR-WF011-01)")
    submitted_at    = models.DateTimeField(null=True, blank=True, editable=False)

    assigned_to     = models.ForeignKey("members.User", null=True, blank=True,
                                        on_delete=models.SET_NULL,
                                        related_name="complaints_assigned",
                                        help_text="APPM CS officer handling this complaint")
    resolution_notes = models.TextField(blank=True,
                                        help_text="Required when resolving (BR-WF011-05)")
    resolved_by     = models.ForeignKey("members.User", null=True, blank=True,
                                        on_delete=models.SET_NULL,
                                        related_name="complaints_resolved")
    resolved_at     = models.DateTimeField(null=True, blank=True, editable=False)

    status          = FSMField(default=Status.OPEN, choices=Status.choices, protected=True)
    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Complaint"
        verbose_name_plural = "Complaints"

    def __str__(self):
        return f"{self.complaint_id} — {self.title[:60]} [{self.status}]"

    def save(self, *args, **kwargs):
        if not self.complaint_id:
            year = timezone.now().year
            count = Complaint.objects.filter(
                complaint_id__startswith=f"CMP-{year}-"
            ).count() + 1
            self.complaint_id = f"CMP-{year}-{count:04d}"
        super().save(*args, **kwargs)

    # ── FSM transitions ──────────────────────────────────────────

    @transition(field=status, source=Status.OPEN, target=Status.UNDER_INVESTIGATION)
    def take_for_investigation(self, assigned_to=None):
        """APPM CS takes the complaint for investigation (BR-WF011-03)."""
        if assigned_to:
            self.assigned_to = assigned_to

    @transition(field=status,
                source=[Status.OPEN, Status.UNDER_INVESTIGATION],
                target=Status.ESCALATED)
    def escalate(self):
        """Escalate the complaint to senior APPM management."""

    @transition(field=status,
                source=[Status.UNDER_INVESTIGATION, Status.ESCALATED],
                target=Status.RESOLVED)
    def resolve(self, notes="", resolved_by=None):
        """Mark complaint resolved. resolution_notes required (BR-WF011-05)."""
        self.resolved_at = timezone.now()
        if notes:
            self.resolution_notes = notes
        if resolved_by:
            self.resolved_by = resolved_by

    @transition(field=status,
                source=[Status.RESOLVED, Status.UNDER_INVESTIGATION, Status.ESCALATED],
                target=Status.CLOSED)
    def close(self):
        """Close the complaint — no further action required."""


class CaseNote(models.Model):
    """
    An immutable note appended to a Complaint.
    BR-WF011-04: cannot be edited or deleted once created.
    """
    complaint   = models.ForeignKey(Complaint, on_delete=models.CASCADE,
                                    related_name="case_notes")
    author      = models.ForeignKey("members.User", null=True, on_delete=models.SET_NULL,
                                    related_name="case_notes_authored")
    note        = models.TextField()
    is_internal = models.BooleanField(default=False,
                                      help_text="Internal notes visible to APPM only")
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "Case Note"
        verbose_name_plural = "Case Notes"

    def __str__(self):
        return (f"{self.complaint.complaint_id} / note by "
                f"{self.author.username if self.author else '—'} @ {self.created_at:%Y-%m-%d %H:%M}")

    def save(self, *args, **kwargs):
        if self.pk:
            raise PermissionError(
                "Case notes are immutable and cannot be modified (BR-WF011-04)."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "Case notes are immutable and cannot be deleted (BR-WF011-04)."
        )
