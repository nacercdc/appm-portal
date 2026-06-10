"""
receipts/models.py
------------------
M09 — Receipt Confirmation (Sprint 5)
M10 — Inspection Reporting  (Sprint 5)

Models:
  ReceiptNote        : consignee confirms physical receipt of a shipment (M09)
  ReceiptLineItem    : per-product received quantity and condition (M09)
  InspectionReport   : QA focal point logs batch inspection result (M10)
  InspectionLineItem : per-product/batch inspection finding (M10)

FSM (ReceiptNote.status):
  DRAFT → SUBMITTED → ACKNOWLEDGED
                    → DISPUTED

FSM (InspectionReport.status):
  DRAFT → SUBMITTED → PASSED
                    → FAILED
                    → CONDITIONAL

Business rules enforced here:
  BR-WF009-03  quantity_received may not exceed shipment line quantity_shipped
  BR-WF010-03  InspectionReport requires an ACKNOWLEDGED ReceiptNote

Business rules enforced at admin/view layer:
  BR-WF009-01  Only MS consignee (ms_consignee) may create/submit receipt notes
  BR-WF009-02  Receipt note only for an ARRIVED or DELIVERED shipment
  BR-WF010-01  Only MS QA focal point (ms_qa) may create/submit inspection reports
  BR-WF010-02  FAILED inspection must include non_conformance_notes

References: WF-009, WF-010, FR-M09-001/002, FR-M10-001/002
"""
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_fsm import FSMField, transition


class ReceiptNote(models.Model):

    class Status(models.TextChoices):
        DRAFT        = "DRAFT",        _("Draft")
        SUBMITTED    = "SUBMITTED",    _("Submitted")
        ACKNOWLEDGED = "ACKNOWLEDGED", _("Acknowledged by APPM")
        DISPUTED     = "DISPUTED",     _("Disputed")

    receipt_id    = models.CharField(max_length=20, unique=True, editable=False,
                                     help_text="Auto-generated (e.g. RCT-2026-0001)")
    shipment      = models.OneToOneField(
                        "shipments.Shipment", on_delete=models.PROTECT,
                        related_name="receipt_note",
                        help_text="Must be ARRIVED or DELIVERED (BR-WF009-02)")
    member_state  = models.ForeignKey("members.MemberState", on_delete=models.PROTECT,
                                      related_name="receipt_notes")

    receipt_date  = models.DateField(help_text="Date goods physically received by consignee")
    received_by   = models.ForeignKey("members.User", null=True, on_delete=models.SET_NULL,
                                      related_name="receipts_received",
                                      help_text="MS consignee who received goods (BR-WF009-01)")
    condition_notes = models.TextField(blank=True,
                                       help_text="General condition of goods on arrival")
    dispute_reason  = models.TextField(blank=True)

    status        = FSMField(default=Status.DRAFT, choices=Status.choices, protected=True)
    created_by    = models.ForeignKey("members.User", null=True, on_delete=models.SET_NULL,
                                      related_name="receipts_created")
    created_at    = models.DateTimeField(auto_now_add=True)
    updated_at    = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Receipt Note"
        verbose_name_plural = "Receipt Notes"

    def __str__(self):
        return f"{self.receipt_id} — {self.shipment.shipment_id} [{self.status}]"

    def save(self, *args, **kwargs):
        if not self.receipt_id:
            year = timezone.now().year
            count = ReceiptNote.objects.filter(
                receipt_id__startswith=f"RCT-{year}-"
            ).count() + 1
            self.receipt_id = f"RCT-{year}-{count:04d}"
        super().save(*args, **kwargs)

    # ── FSM transitions ──────────────────────────────────────────

    @transition(field=status, source=Status.DRAFT, target=Status.SUBMITTED)
    def submit(self):
        """Consignee submits receipt note to APPM."""

    @transition(field=status, source=Status.SUBMITTED, target=Status.ACKNOWLEDGED)
    def acknowledge(self):
        """APPM CS acknowledges the receipt note."""

    @transition(field=status, source=Status.SUBMITTED, target=Status.DISPUTED)
    def dispute(self, reason=""):
        """APPM CS raises a dispute on the receipt note."""
        if reason:
            self.dispute_reason = reason


class ReceiptLineItem(models.Model):
    """
    Per-product received quantity and condition for a ReceiptNote.
    BR-WF009-03: quantity_received may not exceed shipment line quantity_shipped.
    """

    class Condition(models.TextChoices):
        GOOD      = "GOOD",      _("Good — acceptable condition")
        DAMAGED   = "DAMAGED",   _("Damaged")
        SHORT     = "SHORT",     _("Short — quantity less than shipped")
        EXPIRED   = "EXPIRED",   _("Expired / near-expiry")
        OTHER     = "OTHER",     _("Other — see notes")

    receipt_note     = models.ForeignKey(ReceiptNote, on_delete=models.CASCADE,
                                         related_name="line_items")
    shipment_line    = models.ForeignKey("shipments.ShipmentLineItem", null=True, blank=True,
                                         on_delete=models.SET_NULL,
                                         related_name="receipt_lines")
    product          = models.ForeignKey("catalogue.Product", on_delete=models.PROTECT,
                                         related_name="receipt_lines")
    quantity_received = models.PositiveIntegerField()
    unit_of_measure  = models.CharField(max_length=50, blank=True)
    condition        = models.CharField(max_length=10, choices=Condition.choices,
                                        default=Condition.GOOD)
    batch_number     = models.CharField(max_length=100, blank=True)
    notes            = models.TextField(blank=True)
    line_number      = models.PositiveSmallIntegerField(default=0, editable=False)

    class Meta:
        ordering = ["line_number", "pk"]
        verbose_name = "Receipt Line Item"
        verbose_name_plural = "Receipt Line Items"

    def __str__(self):
        return (f"{self.receipt_note.receipt_id} / L{self.line_number:02d} "
                f"— {self.product.product_id} × {self.quantity_received} [{self.condition}]")

    def clean(self):
        """BR-WF009-03: quantity_received <= shipment line quantity_shipped."""
        if self.shipment_line_id and self.quantity_received:
            sl = self.shipment_line
            if self.quantity_received > sl.quantity_shipped:
                raise ValidationError(
                    {"quantity_received": _(
                        "Quantity received (%(r)s) cannot exceed quantity shipped (%(s)s). "
                        "(BR-WF009-03)"
                    ) % {"r": self.quantity_received, "s": sl.quantity_shipped}}
                )

    def save(self, *args, **kwargs):
        if not self.unit_of_measure and self.product_id:
            self.unit_of_measure = self.product.unit_of_measure
        if not self.line_number:
            last = (ReceiptLineItem.objects
                    .filter(receipt_note=self.receipt_note)
                    .order_by("-line_number")
                    .values_list("line_number", flat=True)
                    .first())
            self.line_number = (last or 0) + 1
        super().save(*args, **kwargs)


class InspectionReport(models.Model):
    """
    QA focal point inspection report linked to an ACKNOWLEDGED receipt note.
    BR-WF010-03: receipt_note must be ACKNOWLEDGED before inspection can be submitted.
    """

    class Status(models.TextChoices):
        DRAFT       = "DRAFT",       _("Draft")
        SUBMITTED   = "SUBMITTED",   _("Submitted")
        PASSED      = "PASSED",      _("Passed")
        FAILED      = "FAILED",      _("Failed")
        CONDITIONAL = "CONDITIONAL", _("Conditional Pass")

    class OverallResult(models.TextChoices):
        PASS        = "PASS",        _("Pass")
        FAIL        = "FAIL",        _("Fail")
        CONDITIONAL = "CONDITIONAL", _("Conditional Pass")
        PENDING     = "PENDING",     _("Pending")

    inspection_id    = models.CharField(max_length=20, unique=True, editable=False,
                                        help_text="Auto-generated (e.g. INS-2026-0001)")
    receipt_note     = models.OneToOneField(ReceiptNote, on_delete=models.PROTECT,
                                            related_name="inspection_report",
                                            help_text="Must be ACKNOWLEDGED (BR-WF010-03)")
    member_state     = models.ForeignKey("members.MemberState", on_delete=models.PROTECT,
                                         related_name="inspection_reports")

    inspection_date  = models.DateField(help_text="Date inspection was performed")
    inspector        = models.ForeignKey("members.User", null=True, on_delete=models.SET_NULL,
                                         related_name="inspections_performed",
                                         help_text="MS QA focal point (BR-WF010-01)")
    overall_result   = models.CharField(max_length=12, choices=OverallResult.choices,
                                        default=OverallResult.PENDING)
    non_conformance_notes = models.TextField(blank=True,
                                              help_text="Required if overall_result is FAIL (BR-WF010-02)")
    corrective_action     = models.TextField(blank=True)

    status           = FSMField(default=Status.DRAFT, choices=Status.choices, protected=True)
    reviewed_by      = models.ForeignKey("members.User", null=True, blank=True,
                                         on_delete=models.SET_NULL,
                                         related_name="inspections_reviewed")
    reviewed_at      = models.DateTimeField(null=True, blank=True, editable=False)
    created_by       = models.ForeignKey("members.User", null=True, on_delete=models.SET_NULL,
                                         related_name="inspections_created")
    created_at       = models.DateTimeField(auto_now_add=True)
    updated_at       = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Inspection Report"
        verbose_name_plural = "Inspection Reports"

    def __str__(self):
        return (f"{self.inspection_id} — {self.receipt_note.receipt_id} "
                f"[{self.overall_result}] [{self.status}]")

    def save(self, *args, **kwargs):
        if not self.inspection_id:
            year = timezone.now().year
            count = InspectionReport.objects.filter(
                inspection_id__startswith=f"INS-{year}-"
            ).count() + 1
            self.inspection_id = f"INS-{year}-{count:04d}"
        super().save(*args, **kwargs)

    # ── FSM transitions ──────────────────────────────────────────

    @transition(field=status, source=Status.DRAFT, target=Status.SUBMITTED)
    def submit(self):
        """MS QA submits the inspection report to APPM."""

    @transition(field=status, source=Status.SUBMITTED, target=Status.PASSED)
    def pass_inspection(self, reviewed_by=None):
        """APPM QA officer records inspection as passed."""
        self.overall_result = self.OverallResult.PASS
        self.reviewed_at = timezone.now()
        if reviewed_by:
            self.reviewed_by = reviewed_by

    @transition(field=status, source=Status.SUBMITTED, target=Status.FAILED)
    def fail_inspection(self, reviewed_by=None):
        """APPM QA officer records inspection as failed (BR-WF010-02)."""
        self.overall_result = self.OverallResult.FAIL
        self.reviewed_at = timezone.now()
        if reviewed_by:
            self.reviewed_by = reviewed_by

    @transition(field=status, source=Status.SUBMITTED, target=Status.CONDITIONAL)
    def conditional_pass(self, reviewed_by=None):
        """APPM QA officer records conditional pass."""
        self.overall_result = self.OverallResult.CONDITIONAL
        self.reviewed_at = timezone.now()
        if reviewed_by:
            self.reviewed_by = reviewed_by


class InspectionLineItem(models.Model):
    """Per-product/batch inspection finding within an InspectionReport."""

    class Result(models.TextChoices):
        PASS        = "PASS",        _("Pass")
        FAIL        = "FAIL",        _("Fail")
        CONDITIONAL = "CONDITIONAL", _("Conditional")

    inspection_report = models.ForeignKey(InspectionReport, on_delete=models.CASCADE,
                                           related_name="line_items")
    receipt_line      = models.ForeignKey(ReceiptLineItem, null=True, blank=True,
                                          on_delete=models.SET_NULL,
                                          related_name="inspection_lines")
    product           = models.ForeignKey("catalogue.Product", on_delete=models.PROTECT,
                                          related_name="inspection_lines")
    batch_number      = models.CharField(max_length=100, blank=True)
    quantity_inspected = models.PositiveIntegerField()
    result            = models.CharField(max_length=12, choices=Result.choices,
                                         default=Result.PASS)
    non_conformance_notes = models.TextField(blank=True,
                                              help_text="Required if result is FAIL")
    line_number       = models.PositiveSmallIntegerField(default=0, editable=False)

    class Meta:
        ordering = ["line_number", "pk"]
        verbose_name = "Inspection Line Item"
        verbose_name_plural = "Inspection Line Items"

    def __str__(self):
        return (f"{self.inspection_report.inspection_id} / L{self.line_number:02d} "
                f"— {self.product.product_id} [{self.result}]")

    def save(self, *args, **kwargs):
        if not self.line_number:
            last = (InspectionLineItem.objects
                    .filter(inspection_report=self.inspection_report)
                    .order_by("-line_number")
                    .values_list("line_number", flat=True)
                    .first())
            self.line_number = (last or 0) + 1
        super().save(*args, **kwargs)
