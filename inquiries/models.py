"""
inquiries/models.py
-------------------
M05 — Inquiry Management (Sprint 3)

Models:
  Inquiry         : MS procurement inquiry against the product catalogue
  InquiryLineItem : one product line per inquiry

FSM (Inquiry.status):
  DRAFT → SUBMITTED → UNDER_REVIEW → ACCEPTED → REJECTED
  DRAFT/SUBMITTED   → CANCELLED

Business rules enforced here:
  BR-WF005-02  Inquiry must have ≥1 line item (enforced in admin clean)
  BR-WF005-03  MS must have accepted agreement before submitting (admin gate)

Business rules enforced at admin/view layer:
  BR-WF005-01  Only ms_procurement group may submit
  BR-WF005-04  Only APPM CS (appm_cs group) may accept/reject
  BR-WF005-05  Accepted inquiry unlocks quotation creation

References: WF-005, FR-M05-001/002/003
"""
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_fsm import FSMField, transition


class Inquiry(models.Model):

    class Status(models.TextChoices):
        DRAFT        = "DRAFT",        _("Draft")
        SUBMITTED    = "SUBMITTED",    _("Submitted")
        UNDER_REVIEW = "UNDER_REVIEW", _("Under Review")
        ACCEPTED     = "ACCEPTED",     _("Accepted")
        REJECTED     = "REJECTED",     _("Rejected")
        CANCELLED    = "CANCELLED",    _("Cancelled")

    inquiry_id    = models.CharField(max_length=20, unique=True, editable=False,
                                     help_text="Auto-generated (e.g. INQ-2026-0001)")
    member_state  = models.ForeignKey("members.MemberState", on_delete=models.PROTECT,
                                      related_name="inquiries")
    submitted_by  = models.ForeignKey("members.User", on_delete=models.PROTECT,
                                      related_name="inquiries_submitted",
                                      help_text="MS procurement officer (BR-WF005-01)")
    title         = models.CharField(max_length=300)
    description   = models.TextField(blank=True,
                                     help_text="Procurement context, programme, population covered")
    expected_delivery_date = models.DateField(
        null=True, blank=True,
        help_text="Target delivery date requested by MS")
    delivery_address = models.ForeignKey("members.DeliveryAddress", null=True, blank=True,
                                         on_delete=models.SET_NULL,
                                         related_name="inquiries")
    status        = FSMField(default=Status.DRAFT, choices=Status.choices, protected=True)

    submitted_at  = models.DateTimeField(null=True, blank=True, editable=False)
    reviewed_by   = models.ForeignKey("members.User", null=True, blank=True,
                                      on_delete=models.SET_NULL,
                                      related_name="inquiries_reviewed")
    reviewed_at   = models.DateTimeField(null=True, blank=True, editable=False)
    review_notes  = models.TextField(blank=True,
                                     help_text="APPM CS internal review notes")
    rejection_reason = models.TextField(blank=True,
                                        help_text="Reason communicated to MS on rejection")
    created_at    = models.DateTimeField(auto_now_add=True)
    updated_at    = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Inquiry"
        verbose_name_plural = "Inquiries"

    def __str__(self):
        return f"{self.inquiry_id} — {self.title} [{self.status}]"

    def save(self, *args, **kwargs):
        if not self.inquiry_id:
            year = timezone.now().year
            count = Inquiry.objects.filter(
                inquiry_id__startswith=f"INQ-{year}-"
            ).count() + 1
            self.inquiry_id = f"INQ-{year}-{count:04d}"
        super().save(*args, **kwargs)

    # ── FSM transitions ──────────────────────────────────────────

    @transition(field=status,
                source=Status.DRAFT,
                target=Status.SUBMITTED)
    def submit(self):
        """MS procurement officer submits inquiry for APPM review."""
        self.submitted_at = timezone.now()

    @transition(field=status,
                source=Status.SUBMITTED,
                target=Status.UNDER_REVIEW)
    def take_for_review(self, reviewed_by=None):
        """APPM CS takes ownership of the inquiry."""
        self.reviewed_at = timezone.now()
        if reviewed_by:
            self.reviewed_by = reviewed_by

    @transition(field=status,
                source=Status.UNDER_REVIEW,
                target=Status.ACCEPTED)
    def accept(self):
        """APPM CS accepts the inquiry — unlocks quotation creation."""

    @transition(field=status,
                source=Status.UNDER_REVIEW,
                target=Status.REJECTED)
    def reject(self, reason=""):
        """APPM CS rejects the inquiry with a reason communicated to MS."""
        if reason:
            self.rejection_reason = reason

    @transition(field=status,
                source=[Status.DRAFT, Status.SUBMITTED],
                target=Status.CANCELLED)
    def cancel(self):
        """MS or APPM CS cancels the inquiry before review is completed."""


class InquiryLineItem(models.Model):
    """One product line within an Inquiry."""
    inquiry           = models.ForeignKey(Inquiry, on_delete=models.CASCADE,
                                          related_name="line_items")
    product           = models.ForeignKey("catalogue.Product", on_delete=models.PROTECT,
                                          related_name="inquiry_lines")
    quantity_requested = models.PositiveIntegerField()
    unit_of_measure   = models.CharField(max_length=50, blank=True,
                                         help_text="Defaults to product UoM if blank")
    notes             = models.TextField(blank=True)
    line_number       = models.PositiveSmallIntegerField(default=0, editable=False)

    class Meta:
        ordering = ["line_number", "pk"]
        unique_together = [("inquiry", "product")]
        verbose_name = "Inquiry Line Item"
        verbose_name_plural = "Inquiry Line Items"

    def __str__(self):
        return (f"{self.inquiry.inquiry_id} / L{self.line_number:02d} "
                f"— {self.product.product_id} × {self.quantity_requested}")

    def save(self, *args, **kwargs):
        if not self.unit_of_measure and self.product_id:
            self.unit_of_measure = self.product.unit_of_measure
        if not self.line_number:
            last = (InquiryLineItem.objects
                    .filter(inquiry=self.inquiry)
                    .order_by("-line_number")
                    .values_list("line_number", flat=True)
                    .first())
            self.line_number = (last or 0) + 1
        super().save(*args, **kwargs)
