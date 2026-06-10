"""
orders/models.py
----------------
M07 — Order Management (Sprint 4)

Models:
  Order         : fulfilment order created from an ACCEPTED Quotation
  OrderLineItem : one product line with ordered / delivered quantities

FSM (Order.status):
  PENDING → CONFIRMED → IN_FULFILMENT → COMPLETED
                      → CANCELLED
  PENDING → CANCELLED

Business rules enforced here:
  BR-WF007-01  Order created only from ACCEPTED quotation (enforced in admin clean)
  BR-WF007-05  quantity_delivered may not exceed quantity_ordered

Business rules enforced at admin/view layer:
  BR-WF007-02  Only appm_cs may confirm an order
  BR-WF007-03  Only appm_cs may cancel a PENDING or CONFIRMED order
  BR-WF007-04  IN_FULFILMENT order cannot be cancelled without senior approval
  BR-WF007-06  Order completion requires all line items fully delivered

References: WF-007, FR-M07-001/002/003
"""
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_fsm import FSMField, transition


class Order(models.Model):

    class Status(models.TextChoices):
        PENDING        = "PENDING",        _("Pending Confirmation")
        CONFIRMED      = "CONFIRMED",      _("Confirmed")
        IN_FULFILMENT  = "IN_FULFILMENT",  _("In Fulfilment")
        COMPLETED      = "COMPLETED",      _("Completed")
        CANCELLED      = "CANCELLED",      _("Cancelled")

    order_id           = models.CharField(max_length=20, unique=True, editable=False,
                                          help_text="Auto-generated (e.g. ORD-2026-0001)")
    quotation          = models.OneToOneField(
                             "quotations.Quotation", on_delete=models.PROTECT,
                             related_name="order",
                             help_text="Source quotation — must be ACCEPTED (BR-WF007-01)")
    member_state       = models.ForeignKey("members.MemberState", on_delete=models.PROTECT,
                                           related_name="orders",
                                           help_text="Denormalised from quotation for filtering")

    confirmed_by       = models.ForeignKey("members.User", null=True, blank=True,
                                           on_delete=models.SET_NULL,
                                           related_name="orders_confirmed")
    confirmed_at       = models.DateTimeField(null=True, blank=True, editable=False)

    expected_delivery_date = models.DateField(null=True, blank=True)
    delivery_address       = models.TextField(blank=True,
                                              help_text="Consignee delivery address")

    cancelled_by       = models.ForeignKey("members.User", null=True, blank=True,
                                           on_delete=models.SET_NULL,
                                           related_name="orders_cancelled")
    cancelled_at       = models.DateTimeField(null=True, blank=True, editable=False)
    cancellation_reason = models.TextField(blank=True)

    status             = FSMField(default=Status.PENDING, choices=Status.choices, protected=True)
    notes              = models.TextField(blank=True)
    created_by         = models.ForeignKey("members.User", null=True, on_delete=models.SET_NULL,
                                           related_name="orders_created")
    created_at         = models.DateTimeField(auto_now_add=True)
    updated_at         = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Order"
        verbose_name_plural = "Orders"

    def __str__(self):
        return f"{self.order_id} — {self.member_state} [{self.status}]"

    def save(self, *args, **kwargs):
        if not self.order_id:
            year = timezone.now().year
            count = Order.objects.filter(
                order_id__startswith=f"ORD-{year}-"
            ).count() + 1
            self.order_id = f"ORD-{year}-{count:04d}"
        super().save(*args, **kwargs)

    # ── FSM transitions ──────────────────────────────────────────

    @transition(field=status, source=Status.PENDING, target=Status.CONFIRMED)
    def confirm(self, confirmed_by=None):
        """APPM CS confirms the order with the supplier (BR-WF007-02)."""
        self.confirmed_at = timezone.now()
        if confirmed_by:
            self.confirmed_by = confirmed_by

    @transition(field=status, source=Status.CONFIRMED, target=Status.IN_FULFILMENT)
    def start_fulfilment(self):
        """First shipment dispatched — order moves to in-fulfilment."""

    @transition(field=status, source=Status.IN_FULFILMENT, target=Status.COMPLETED)
    def complete(self):
        """All line items fully delivered — order complete (BR-WF007-06)."""

    @transition(field=status, source=[Status.PENDING, Status.CONFIRMED], target=Status.CANCELLED)
    def cancel(self, reason="", cancelled_by=None):
        """Cancel the order (BR-WF007-03). IN_FULFILMENT requires senior approval."""
        self.cancelled_at = timezone.now()
        if cancelled_by:
            self.cancelled_by = cancelled_by
        if reason:
            self.cancellation_reason = reason


class OrderLineItem(models.Model):
    """
    One product line within an Order.
    Quantities locked from quotation; delivery quantity tracked here.
    BR-WF007-05: quantity_delivered may not exceed quantity_ordered.
    """
    order            = models.ForeignKey(Order, on_delete=models.CASCADE,
                                         related_name="line_items")
    quotation_line   = models.ForeignKey("quotations.QuotationLineItem", null=True, blank=True,
                                         on_delete=models.SET_NULL,
                                         related_name="order_lines")
    product          = models.ForeignKey("catalogue.Product", on_delete=models.PROTECT,
                                         related_name="order_lines")
    quantity_ordered   = models.PositiveIntegerField()
    quantity_delivered = models.PositiveIntegerField(default=0,
                                                      help_text="Updated as shipments arrive (BR-WF007-05)")
    unit_of_measure  = models.CharField(max_length=50, blank=True)
    unit_price       = models.DecimalField(max_digits=12, decimal_places=4,
                                           default=Decimal("0.0000"))
    total_price      = models.DecimalField(max_digits=14, decimal_places=2,
                                           editable=False, default=Decimal("0.00"))
    line_number      = models.PositiveSmallIntegerField(default=0, editable=False)
    notes            = models.TextField(blank=True)

    class Meta:
        ordering = ["line_number", "pk"]
        verbose_name = "Order Line Item"
        verbose_name_plural = "Order Line Items"

    def __str__(self):
        return (f"{self.order.order_id} / L{self.line_number:02d} "
                f"— {self.product.product_id} × {self.quantity_ordered} "
                f"(delivered: {self.quantity_delivered})")

    def clean(self):
        if self.quantity_delivered > self.quantity_ordered:
            raise ValidationError(
                {"quantity_delivered": _(
                    "Delivered quantity (%(d)s) cannot exceed ordered quantity (%(o)s). "
                    "(BR-WF007-05)"
                ) % {"d": self.quantity_delivered, "o": self.quantity_ordered}}
            )

    def save(self, *args, **kwargs):
        self.total_price = Decimal(str(self.quantity_ordered)) * self.unit_price
        if not self.unit_of_measure and self.product_id:
            self.unit_of_measure = self.product.unit_of_measure
        if not self.line_number:
            last = (OrderLineItem.objects
                    .filter(order=self.order)
                    .order_by("-line_number")
                    .values_list("line_number", flat=True)
                    .first())
            self.line_number = (last or 0) + 1
        super().save(*args, **kwargs)

    @property
    def is_fully_delivered(self):
        return self.quantity_delivered >= self.quantity_ordered
