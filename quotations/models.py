"""
quotations/models.py
--------------------
M06 — Quotation Management (Sprint 3)

Models:
  Quotation         : APPM cost estimate issued to MS against an accepted Inquiry
  QuotationLineItem : one product line with pricing

FSM (Quotation.status):
  DRAFT → ISSUED → ACCEPTED
                 → DECLINED
                 → EXPIRED
  DRAFT → SUPERSEDED  (when a revised quotation is created for the same inquiry)

Business rules enforced here:
  BR-WF006-01  Quotation only for ACCEPTED inquiry (enforced in admin clean)
  BR-WF006-07  Pricing lives here only, never in catalogue (BR-WF003-02)

Business rules enforced at admin/view layer:
  BR-WF006-02  Only appm_procurement prepares quotations
  BR-WF006-03  Only appm_cs issues quotations
  BR-WF006-04  valid_until must be ≥ issue date + 7 days
  BR-WF006-05  Only ms_authoriser (MS-R06) may accept/decline
  BR-WF006-06  Accepted quotation → order creation (future M07)

References: WF-006, FR-M06-001/002/003
"""
from decimal import Decimal
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_fsm import FSMField, transition


class Quotation(models.Model):

    class Status(models.TextChoices):
        DRAFT      = "DRAFT",      _("Draft")
        ISSUED     = "ISSUED",     _("Issued to MS")
        ACCEPTED   = "ACCEPTED",   _("Accepted by MS")
        DECLINED   = "DECLINED",   _("Declined by MS")
        EXPIRED    = "EXPIRED",    _("Expired")
        SUPERSEDED = "SUPERSEDED", _("Superseded")

    class Currency(models.TextChoices):
        USD = "USD", _("US Dollar")
        EUR = "EUR", _("Euro")

    class Incoterms(models.TextChoices):
        CIF = "CIF", _("CIF — Cost, Insurance & Freight")
        FOB = "FOB", _("FOB — Free on Board")
        EXW = "EXW", _("EXW — Ex Works")
        DAP = "DAP", _("DAP — Delivered at Place")

    quotation_id  = models.CharField(max_length=20, unique=True, editable=False,
                                     help_text="Auto-generated (e.g. QUO-2026-0001)")
    inquiry       = models.ForeignKey("inquiries.Inquiry", on_delete=models.PROTECT,
                                      related_name="quotations",
                                      help_text="Must be in ACCEPTED status (BR-WF006-01)")
    version       = models.PositiveSmallIntegerField(default=1,
                                                      help_text="Revision counter (1 = original)")

    prepared_by   = models.ForeignKey("members.User", null=True, on_delete=models.SET_NULL,
                                      related_name="quotations_prepared",
                                      help_text="APPM Procurement Officer (BR-WF006-02)")
    issued_by     = models.ForeignKey("members.User", null=True, blank=True,
                                      on_delete=models.SET_NULL,
                                      related_name="quotations_issued",
                                      help_text="APPM CS Officer (BR-WF006-03)")
    issued_at     = models.DateTimeField(null=True, blank=True, editable=False)
    valid_until   = models.DateField(help_text="Quotation expiry date (≥ issue + 7 days, BR-WF006-04)")

    currency      = models.CharField(max_length=3, choices=Currency.choices,
                                     default=Currency.USD)
    incoterms     = models.CharField(max_length=3, choices=Incoterms.choices,
                                     default=Incoterms.CIF)
    total_amount  = models.DecimalField(max_digits=14, decimal_places=2,
                                        default=Decimal("0.00"), editable=False,
                                        help_text="Sum of line item totals (auto-computed)")
    notes         = models.TextField(blank=True)

    status        = FSMField(default=Status.DRAFT, choices=Status.choices, protected=True)

    responded_by  = models.ForeignKey("members.User", null=True, blank=True,
                                      on_delete=models.SET_NULL,
                                      related_name="quotations_responded",
                                      help_text="MS Authoriser (BR-WF006-05)")
    responded_at  = models.DateTimeField(null=True, blank=True, editable=False)
    decline_reason = models.TextField(blank=True)

    created_at    = models.DateTimeField(auto_now_add=True)
    updated_at    = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        unique_together = [("inquiry", "version")]
        verbose_name = "Quotation"
        verbose_name_plural = "Quotations"

    def __str__(self):
        return (f"{self.quotation_id} v{self.version} "
                f"— {self.inquiry.inquiry_id} [{self.status}]")

    def save(self, *args, **kwargs):
        if not self.quotation_id:
            year = timezone.now().year
            count = Quotation.objects.filter(
                quotation_id__startswith=f"QUO-{year}-"
            ).count() + 1
            self.quotation_id = f"QUO-{year}-{count:04d}"
        super().save(*args, **kwargs)

    def recompute_total(self):
        """Recalculate total_amount from line items and save."""
        total = self.line_items.aggregate(
            s=models.Sum("total_price")
        )["s"] or Decimal("0.00")
        Quotation.objects.filter(pk=self.pk).update(total_amount=total)

    # ── FSM transitions ──────────────────────────────────────────

    @transition(field=status,
                source=Status.DRAFT,
                target=Status.ISSUED)
    def issue(self, issued_by=None):
        """APPM CS issues the quotation to the MS (BR-WF006-03)."""
        self.issued_at = timezone.now()
        if issued_by:
            self.issued_by = issued_by

    @transition(field=status,
                source=Status.ISSUED,
                target=Status.ACCEPTED)
    def accept(self, responded_by=None):
        """MS Authoriser accepts the quotation (BR-WF006-05)."""
        self.responded_at = timezone.now()
        if responded_by:
            self.responded_by = responded_by

    @transition(field=status,
                source=Status.ISSUED,
                target=Status.DECLINED)
    def decline(self, reason="", responded_by=None):
        """MS Authoriser declines the quotation (BR-WF006-05)."""
        self.responded_at = timezone.now()
        if responded_by:
            self.responded_by = responded_by
        if reason:
            self.decline_reason = reason

    @transition(field=status,
                source=Status.ISSUED,
                target=Status.EXPIRED)
    def expire(self):
        """Triggered by management command when valid_until has passed."""

    @transition(field=status,
                source=Status.DRAFT,
                target=Status.SUPERSEDED)
    def supersede(self):
        """Called when a new revision is created for the same inquiry."""


class QuotationLineItem(models.Model):
    """One priced product line within a Quotation (BR-WF006-07)."""
    quotation        = models.ForeignKey(Quotation, on_delete=models.CASCADE,
                                         related_name="line_items")
    inquiry_line     = models.ForeignKey("inquiries.InquiryLineItem", null=True, blank=True,
                                         on_delete=models.SET_NULL,
                                         related_name="quotation_lines",
                                         help_text="Source inquiry line (optional)")
    product          = models.ForeignKey("catalogue.Product", on_delete=models.PROTECT,
                                         related_name="quotation_lines")
    quantity         = models.PositiveIntegerField()
    unit_of_measure  = models.CharField(max_length=50, blank=True)
    unit_price       = models.DecimalField(max_digits=12, decimal_places=4,
                                           help_text="Price per unit in quotation currency (BR-WF006-07)")
    total_price      = models.DecimalField(max_digits=14, decimal_places=2,
                                           editable=False, default=Decimal("0.00"))
    lead_time_days   = models.PositiveSmallIntegerField(default=0,
                                                         help_text="Estimated lead time in days")
    notes            = models.TextField(blank=True)
    line_number      = models.PositiveSmallIntegerField(default=0, editable=False)

    class Meta:
        ordering = ["line_number", "pk"]
        verbose_name = "Quotation Line Item"
        verbose_name_plural = "Quotation Line Items"

    def __str__(self):
        return (f"{self.quotation.quotation_id} / L{self.line_number:02d} "
                f"— {self.product.product_id} × {self.quantity} @ {self.unit_price}")

    def save(self, *args, **kwargs):
        # Compute total_price
        self.total_price = Decimal(str(self.quantity)) * self.unit_price
        # Default UoM from product
        if not self.unit_of_measure and self.product_id:
            self.unit_of_measure = self.product.unit_of_measure
        # Auto line_number
        if not self.line_number:
            last = (QuotationLineItem.objects
                    .filter(quotation=self.quotation)
                    .order_by("-line_number")
                    .values_list("line_number", flat=True)
                    .first())
            self.line_number = (last or 0) + 1
        super().save(*args, **kwargs)
        # Recompute quotation total
        self.quotation.recompute_total()
