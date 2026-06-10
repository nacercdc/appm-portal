"""
planning/models.py
------------------
M15 — Procurement Planning Support
"""
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_fsm import FSMField, transition


# ── Planning Cycle ────────────────────────────────────────────────

class PlanningCycle(models.Model):

    class CycleType(models.TextChoices):
        ANNUAL = "ANNUAL", _("Annual")
        Q1     = "Q1",     _("Q1 (Jan–Mar)")
        Q2     = "Q2",     _("Q2 (Apr–Jun)")
        Q3     = "Q3",     _("Q3 (Jul–Sep)")
        Q4     = "Q4",     _("Q4 (Oct–Dec)")

    class Status(models.TextChoices):
        OPEN   = "OPEN",   _("Open")
        CLOSED = "CLOSED", _("Closed")

    cycle_id    = models.CharField(max_length=20, unique=True, editable=False,
                                   verbose_name=_("Cycle ID"))
    name        = models.CharField(max_length=100, verbose_name=_("Name"))
    cycle_type  = models.CharField(max_length=10, choices=CycleType.choices,
                                   verbose_name=_("Cycle Type"))
    year        = models.PositiveSmallIntegerField(verbose_name=_("Year"))
    start_date  = models.DateField(verbose_name=_("Start Date"))
    end_date    = models.DateField(verbose_name=_("End Date"))
    submission_deadline = models.DateField(null=True, blank=True,
                                           verbose_name=_("Submission Deadline"))
    status      = models.CharField(max_length=10, choices=Status.choices,
                                   default=Status.OPEN, verbose_name=_("Status"))
    notes       = models.TextField(blank=True, verbose_name=_("Notes"))
    created_by  = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="cycles_created",
    )
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-year", "cycle_type"]
        verbose_name = _("Planning Cycle")
        verbose_name_plural = _("Planning Cycles")

    def __str__(self):
        return f"{self.cycle_id} — {self.name} [{self.status}]"

    def save(self, *args, **kwargs):
        if not self.cycle_id:
            year = self.year or timezone.now().year
            count = PlanningCycle.objects.filter(
                cycle_id__startswith=f"CYC-{year}-"
            ).count() + 1
            self.cycle_id = f"CYC-{year}-{count:04d}"
        super().save(*args, **kwargs)

    def close(self):
        self.status = self.Status.CLOSED
        self.save(update_fields=["status", "updated_at"])


# ── Procurement Plan ──────────────────────────────────────────────

class ProcurementPlan(models.Model):

    class Status(models.TextChoices):
        DRAFT     = "DRAFT",     _("Draft")
        SUBMITTED = "SUBMITTED", _("Submitted")
        APPROVED  = "APPROVED",  _("Approved")
        REJECTED  = "REJECTED",  _("Rejected")
        ACTIVE    = "ACTIVE",    _("Active")
        CLOSED    = "CLOSED",    _("Closed")
        CANCELLED = "CANCELLED", _("Cancelled")

    plan_id      = models.CharField(max_length=20, unique=True, editable=False,
                                    verbose_name=_("Plan ID"))
    member_state = models.ForeignKey(
        "members.MemberState", on_delete=models.PROTECT,
        related_name="procurement_plans", verbose_name=_("Member State"),
    )
    cycle        = models.ForeignKey(
        PlanningCycle, on_delete=models.PROTECT,
        related_name="plans", verbose_name=_("Planning Cycle"),
    )
    title        = models.CharField(max_length=200, verbose_name=_("Title"))
    description  = models.TextField(blank=True, verbose_name=_("Description"))
    total_budget = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        verbose_name=_("Total Budget (USD)"),
    )
    currency     = models.CharField(max_length=3, default="USD",
                                    verbose_name=_("Currency"))
    status       = FSMField(default=Status.DRAFT, protected=True,
                            verbose_name=_("Status"))
    submitted_at     = models.DateTimeField(null=True, blank=True)
    approved_at      = models.DateTimeField(null=True, blank=True)
    rejected_at      = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True,
                                        verbose_name=_("Rejection Reason"))
    created_by   = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="plans_created",
        verbose_name=_("Created By"),
    )
    reviewed_by  = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="plans_reviewed",
        verbose_name=_("Reviewed By"),
    )
    notes        = models.TextField(blank=True, verbose_name=_("Notes"))
    created_at   = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        unique_together = [("member_state", "cycle")]
        verbose_name = _("Procurement Plan")
        verbose_name_plural = _("Procurement Plans")

    def __str__(self):
        return f"{self.plan_id} — {self.member_state} [{self.status}]"

    def save(self, *args, **kwargs):
        if not self.plan_id:
            year = timezone.now().year
            count = ProcurementPlan.objects.filter(
                plan_id__startswith=f"PLN-{year}-"
            ).count() + 1
            self.plan_id = f"PLN-{year}-{count:04d}"
        super().save(*args, **kwargs)

    # ── FSM transitions ──────────────────────────────────────────

    @transition(field=status, source=Status.DRAFT, target=Status.SUBMITTED)
    def submit(self):
        self.submitted_at = timezone.now()

    @transition(field=status, source=Status.SUBMITTED, target=Status.APPROVED)
    def approve(self):
        self.approved_at = timezone.now()

    @transition(field=status, source=Status.SUBMITTED, target=Status.REJECTED)
    def reject(self, reason=""):
        self.rejected_at = timezone.now()
        self.rejection_reason = reason

    @transition(field=status, source=Status.REJECTED, target=Status.DRAFT)
    def reopen(self):
        pass

    @transition(field=status, source=Status.APPROVED, target=Status.ACTIVE)
    def activate(self):
        pass

    @transition(field=status,
                source=[Status.APPROVED, Status.ACTIVE],
                target=Status.CANCELLED)
    def cancel(self):
        pass

    @transition(field=status, source=Status.ACTIVE, target=Status.CLOSED)
    def close(self):
        pass

    # ── Computed properties ──────────────────────────────────────

    @property
    def estimated_total(self):
        from django.db.models import Sum
        result = self.items.aggregate(total=Sum("estimated_budget"))["total"]
        return result or Decimal("0")

    @property
    def items_count(self):
        return self.items.count()

    @property
    def converted_items_count(self):
        return self.items.filter(inquiry_line_item__isnull=False).count()


# ── Procurement Plan Item ─────────────────────────────────────────

class ProcurementPlanItem(models.Model):

    class Priority(models.TextChoices):
        HIGH   = "HIGH",   _("High")
        MEDIUM = "MEDIUM", _("Medium")
        LOW    = "LOW",    _("Low")

    plan                   = models.ForeignKey(
        ProcurementPlan, on_delete=models.CASCADE,
        related_name="items", verbose_name=_("Plan"),
    )
    product                = models.ForeignKey(
        "catalogue.Product", on_delete=models.PROTECT,
        related_name="plan_items", verbose_name=_("Product"),
    )
    line_number            = models.PositiveSmallIntegerField(
        editable=False, verbose_name=_("Line #"),
    )
    estimated_quantity     = models.PositiveIntegerField(
        verbose_name=_("Estimated Quantity"),
    )
    unit_of_measure        = models.CharField(max_length=50, blank=True,
                                              verbose_name=_("Unit of Measure"))
    estimated_budget       = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        verbose_name=_("Estimated Budget (USD)"),
    )
    priority               = models.CharField(
        max_length=10, choices=Priority.choices, default=Priority.MEDIUM,
        verbose_name=_("Priority"),
    )
    expected_delivery_date = models.DateField(
        null=True, blank=True, verbose_name=_("Expected Delivery Date"),
    )
    notes                  = models.TextField(blank=True, verbose_name=_("Notes"))
    # Traceability: set when this item is converted to an inquiry line
    inquiry_line_item      = models.OneToOneField(
        "inquiries.InquiryLineItem",
        null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name="plan_item",
        verbose_name=_("Inquiry Line Item"),
    )
    created_at             = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["plan", "line_number"]
        unique_together = [("plan", "line_number")]
        verbose_name = _("Plan Item")
        verbose_name_plural = _("Plan Items")

    def __str__(self):
        return (f"{self.plan.plan_id} / L{self.line_number:02d} "
                f"— {self.product.name} × {self.estimated_quantity}")

    def save(self, *args, **kwargs):
        if not self.line_number:
            count = ProcurementPlanItem.objects.filter(plan=self.plan).count()
            self.line_number = count + 1
        if not self.unit_of_measure and self.product_id:
            self.unit_of_measure = self.product.unit_of_measure
        super().save(*args, **kwargs)

    @property
    def is_converted(self):
        return self.inquiry_line_item_id is not None
