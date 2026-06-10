"""
funding/models.py
-----------------
Sprint 0 stub — FXRate model scaffolded now (ADL-030).
FundingAccount and FundingEntry added in Sprint 4.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


class FXRate(models.Model):
    """
    Manually-entered FX rates by APPM-R03 (ADL-030).
    History retained — records never deleted.
    """
    from_currency = models.CharField(max_length=3, help_text="ISO 4217, e.g. USD")
    to_currency   = models.CharField(max_length=3, help_text="ISO 4217, e.g. EUR")
    rate          = models.DecimalField(max_digits=16, decimal_places=8,
                                        help_text="1 unit of from_currency = rate units of to_currency")
    effective_date = models.DateField(default=timezone.now)
    entered_by    = models.ForeignKey(settings.AUTH_USER_MODEL, null=True,
                                      on_delete=models.SET_NULL, related_name="fx_rates_entered")
    created_at    = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering        = ["-effective_date", "from_currency"]
        verbose_name    = "FX Rate"
        verbose_name_plural = "FX Rates"
        indexes         = [models.Index(fields=["from_currency", "to_currency", "effective_date"])]

    def __str__(self):
        return f"1 {self.from_currency} = {self.rate} {self.to_currency} (eff. {self.effective_date})"

    @classmethod
    def get_rate(cls, from_currency, to_currency, on_date=None):
        """
        Return the most recent rate at or before on_date.
        Returns Decimal(1) if currencies are identical.
        Raises FXRate.DoesNotExist if no rate found.
        """
        from decimal import Decimal
        if from_currency == to_currency:
            return Decimal("1")
        on_date = on_date or timezone.now().date()
        return cls.objects.filter(
            from_currency=from_currency,
            to_currency=to_currency,
            effective_date__lte=on_date,
        ).order_by("-effective_date").values_list("rate", flat=True).first() or (
            cls.objects.filter(
                from_currency=from_currency, to_currency=to_currency
            ).order_by("-effective_date").values_list("rate", flat=True).get()
        )
