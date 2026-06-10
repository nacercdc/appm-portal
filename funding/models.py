"""
funding/models.py
-----------------
M04 — Funding Visibility.

Models:
  FXRate           — manually-entered FX rates (Sprint 0 stub, unchanged)
  FundingSource    — donor/fund pool with total allocation
  FundingAllocation — links a FundingSource to an Order with a committed amount

Business rules:
  BR-WF004-01  FundingAllocation.committed_amount <= FundingSource.available_balance
  BR-WF004-02  FundingSource.available_balance = total_amount - sum(committed_amounts)
  BR-WF004-03  FundingAllocation committed_amount > 0
"""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class FXRate(models.Model):
    """
    Manually-entered FX rates by APPM-R03 (ADL-030).
    History retained — records never deleted.
    """
    from_currency  = models.CharField(max_length=3, help_text="ISO 4217, e.g. USD")
    to_currency    = models.CharField(max_length=3, help_text="ISO 4217, e.g. EUR")
    rate           = models.DecimalField(max_digits=16, decimal_places=8,
                                         help_text="1 unit of from_currency = rate units of to_currency")
    effective_date = models.DateField(default=timezone.now)
    entered_by     = models.ForeignKey(settings.AUTH_USER_MODEL, null=True,
                                       on_delete=models.SET_NULL,
                                       related_name="fx_rates_entered")
    created_at     = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering         = ["-effective_date", "from_currency"]
        verbose_name     = "FX Rate"
        verbose_name_plural = "FX Rates"
        indexes          = [models.Index(
            fields=["from_currency", "to_currency", "effective_date"],
            name="funding_fxr_from_cu_62ba37_idx",
        )]

    def __str__(self):
        return (f"1 {self.from_currency} = {self.rate} {self.to_currency} "
                f"(eff. {self.effective_date})")

    @classmethod
    def get_rate(cls, from_currency, to_currency, on_date=None):
        """
        Return the most recent rate at or before on_date.
        Returns Decimal(1) if currencies are identical.
        Raises FXRate.DoesNotExist if no rate found.
        """
        if from_currency == to_currency:
            return Decimal("1")
        on_date = on_date or timezone.now().date()
        rate = cls.objects.filter(
            from_currency=from_currency,
            to_currency=to_currency,
            effective_date__lte=on_date,
        ).order_by("-effective_date").values_list("rate", flat=True).first()
        if rate is None:
            raise cls.DoesNotExist(
                f"No FX rate found for {from_currency}/{to_currency} on {on_date}"
            )
        return rate


class FundingSource(models.Model):
    """
    A donor-funded pool that finances procurement orders.
    """
    class FundType(models.TextChoices):
        GRANT       = "GRANT",       _("Grant")
        LOAN        = "LOAN",        _("Loan")
        BUDGET_LINE = "BUDGET_LINE", _("Budget Line")
        REVOLVING   = "REVOLVING",   _("Revolving Fund")
        OTHER       = "OTHER",       _("Other")

    class Status(models.TextChoices):
        ACTIVE    = "ACTIVE",    _("Active")
        SUSPENDED = "SUSPENDED", _("Suspended")
        EXHAUSTED = "EXHAUSTED", _("Exhausted")
        CLOSED    = "CLOSED",    _("Closed")

    fund_id      = models.CharField(max_length=20, unique=True, editable=False,
                                    help_text="Auto-generated, e.g. FND-2026-0001")
    name         = models.CharField(max_length=255)
    donor        = models.CharField(max_length=255, blank=True,
                                    help_text="Donor or funding body name")
    fund_type    = models.CharField(max_length=20, choices=FundType.choices,
                                    default=FundType.GRANT)
    currency     = models.CharField(max_length=3, default="USD",
                                    help_text="ISO 4217")
    total_amount = models.DecimalField(max_digits=18, decimal_places=2)
    start_date   = models.DateField(null=True, blank=True)
    end_date     = models.DateField(null=True, blank=True)
    status       = models.CharField(max_length=20, choices=Status.choices,
                                    default=Status.ACTIVE)
    notes        = models.TextField(blank=True)
    created_by   = models.ForeignKey(settings.AUTH_USER_MODEL, null=True,
                                     on_delete=models.SET_NULL,
                                     related_name="funding_sources_created")
    created_at   = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)

    class Meta:
        ordering         = ["-created_at"]
        verbose_name     = "Funding Source"
        verbose_name_plural = "Funding Sources"

    def __str__(self):
        return f"{self.fund_id} — {self.name} ({self.currency})"

    def save(self, *args, **kwargs):
        if not self.fund_id:
            year = timezone.now().year
            last = FundingSource.objects.filter(
                fund_id__startswith=f"FND-{year}-"
            ).order_by("-fund_id").first()
            seq = (int(last.fund_id.split("-")[-1]) + 1) if last else 1
            self.fund_id = f"FND-{year}-{seq:04d}"
        super().save(*args, **kwargs)

    @property
    def committed_amount(self):
        """Sum of all allocations against this source (BR-WF004-02)."""
        result = self.allocations.aggregate(total=models.Sum("committed_amount"))["total"]
        return result or Decimal("0")

    @property
    def available_balance(self):
        """Remaining uncommitted balance (BR-WF004-02)."""
        return self.total_amount - self.committed_amount


class FundingAllocation(models.Model):
    """
    Links a FundingSource to an Order with a committed amount.
    Multiple allocations may fund a single order (split funding).
    """
    funding_source   = models.ForeignKey(FundingSource, on_delete=models.PROTECT,
                                         related_name="allocations")
    order            = models.ForeignKey("orders.Order", on_delete=models.PROTECT,
                                         related_name="funding_allocations")
    committed_amount = models.DecimalField(max_digits=18, decimal_places=2,
                                           help_text="Amount committed from this source")
    currency         = models.CharField(max_length=3, default="USD")
    allocation_date  = models.DateField(default=timezone.now)
    notes            = models.TextField(blank=True)
    allocated_by     = models.ForeignKey(settings.AUTH_USER_MODEL, null=True,
                                         on_delete=models.SET_NULL,
                                         related_name="funding_allocations_created")
    created_at       = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering        = ["-created_at"]
        verbose_name    = "Funding Allocation"
        verbose_name_plural = "Funding Allocations"
        unique_together = [("funding_source", "order")]

    def __str__(self):
        return (f"{self.funding_source.fund_id} → "
                f"{self.order.order_id} ({self.currency} {self.committed_amount})")

    def clean(self):
        # BR-WF004-03: committed_amount must be positive
        if self.committed_amount is not None and self.committed_amount <= 0:
            raise ValidationError({
                "committed_amount": _(
                    "Committed amount must be greater than zero (BR-WF004-03)."
                )
            })
        # BR-WF004-01: cannot over-commit the source
        if self.funding_source_id and self.committed_amount is not None:
            source = self.funding_source
            existing = source.allocations.exclude(pk=self.pk).aggregate(
                total=models.Sum("committed_amount")
            )["total"] or Decimal("0")
            if existing + self.committed_amount > source.total_amount:
                raise ValidationError({
                    "committed_amount": _(
                        f"Committed amount exceeds available balance "
                        f"({source.currency} {source.total_amount - existing:.2f} "
                        f"remaining) (BR-WF004-01)."
                    )
                })
