"""
shipments/models.py
-------------------
M08 — Shipment & Delivery Tracking (Sprint 4)

Models:
  Shipment         : physical dispatch of goods against an Order
  ShipmentLineItem : one product line within a shipment with batch/expiry detail

FSM (Shipment.status):
  SCHEDULED → DISPATCHED → IN_TRANSIT → ARRIVED → DELIVERED
  DISPATCHED → DELAYED → IN_TRANSIT  (delay and resume)
  SCHEDULED/DISPATCHED/IN_TRANSIT/DELAYED → CANCELLED

Business rules enforced here:
  BR-WF008-05  quantity_shipped per line may not exceed remaining undelivered on order line

Business rules enforced at admin/view layer:
  BR-WF008-01  Shipment only for a CONFIRMED or IN_FULFILMENT order
  BR-WF008-02  Only appm_logistics may dispatch / update shipment status
  BR-WF008-03  Dispatch requires ≥1 line item
  BR-WF008-04  actual_arrival mandatory before ARRIVED transition
  BR-WF008-06  ARRIVED triggers quantity_delivered update on OrderLineItem

References: WF-008, FR-M08-001/002/003
"""
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_fsm import FSMField, transition


class Shipment(models.Model):

    class Status(models.TextChoices):
        SCHEDULED  = "SCHEDULED",  _("Scheduled")
        DISPATCHED = "DISPATCHED", _("Dispatched")
        IN_TRANSIT = "IN_TRANSIT", _("In Transit")
        DELAYED    = "DELAYED",    _("Delayed")
        ARRIVED    = "ARRIVED",    _("Arrived at Destination")
        DELIVERED  = "DELIVERED",  _("Delivered to Consignee")
        CANCELLED  = "CANCELLED",  _("Cancelled")

    shipment_id        = models.CharField(max_length=20, unique=True, editable=False,
                                          help_text="Auto-generated (e.g. SHP-2026-0001)")
    order              = models.ForeignKey("orders.Order", on_delete=models.PROTECT,
                                           related_name="shipments",
                                           help_text="Must be CONFIRMED or IN_FULFILMENT (BR-WF008-01)")
    member_state       = models.ForeignKey("members.MemberState", on_delete=models.PROTECT,
                                           related_name="shipments",
                                           help_text="Denormalised from order for filtering")

    # Logistics details
    carrier            = models.CharField(max_length=200, blank=True,
                                          help_text="Shipping carrier / freight forwarder")
    tracking_reference = models.CharField(max_length=100, blank=True,
                                          help_text="Carrier tracking / AWB / BL number")
    origin_country     = models.CharField(max_length=100, blank=True)
    destination_port   = models.CharField(max_length=200, blank=True,
                                          help_text="Port / border crossing / airport of entry")
    incoterms          = models.CharField(max_length=3, blank=True,
                                          help_text="Incoterms — inherited from quotation")

    # Dates
    scheduled_dispatch_date = models.DateField(null=True, blank=True)
    actual_dispatch_date    = models.DateField(null=True, blank=True, editable=False)
    estimated_arrival       = models.DateField(null=True, blank=True)
    actual_arrival          = models.DateField(null=True, blank=True,
                                               help_text="Required before ARRIVED transition (BR-WF008-04)")

    # Status transitions
    delay_reason       = models.TextField(blank=True)
    cancellation_reason = models.TextField(blank=True)

    status             = FSMField(default=Status.SCHEDULED, choices=Status.choices, protected=True)
    notes              = models.TextField(blank=True)
    created_by         = models.ForeignKey("members.User", null=True, on_delete=models.SET_NULL,
                                           related_name="shipments_created")
    created_at         = models.DateTimeField(auto_now_add=True)
    updated_at         = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Shipment"
        verbose_name_plural = "Shipments"

    def __str__(self):
        return f"{self.shipment_id} — {self.order.order_id} [{self.status}]"

    def save(self, *args, **kwargs):
        if not self.shipment_id:
            year = timezone.now().year
            count = Shipment.objects.filter(
                shipment_id__startswith=f"SHP-{year}-"
            ).count() + 1
            self.shipment_id = f"SHP-{year}-{count:04d}"
        super().save(*args, **kwargs)

    # ── FSM transitions ──────────────────────────────────────────

    @transition(field=status, source=Status.SCHEDULED, target=Status.DISPATCHED)
    def dispatch(self):
        """Goods leave origin. Triggers order.start_fulfilment() if first shipment."""
        self.actual_dispatch_date = timezone.now().date()
        # Move order to IN_FULFILMENT on first dispatch
        order = self.order
        if order.status == "CONFIRMED":
            order.start_fulfilment()
            order.save()

    @transition(field=status, source=Status.DISPATCHED, target=Status.IN_TRANSIT)
    def mark_in_transit(self):
        """Goods confirmed in transit (customs cleared / vessel departed)."""

    @transition(field=status, source=[Status.DISPATCHED, Status.IN_TRANSIT], target=Status.DELAYED)
    def mark_delayed(self, reason=""):
        """Flag shipment as delayed."""
        if reason:
            self.delay_reason = reason

    @transition(field=status, source=Status.DELAYED, target=Status.IN_TRANSIT)
    def resume(self):
        """Delay resolved — shipment back in transit."""

    @transition(field=status, source=[Status.IN_TRANSIT, Status.DELAYED], target=Status.ARRIVED)
    def mark_arrived(self):
        """
        Goods arrived at destination port / warehouse.
        BR-WF008-04: actual_arrival must be set before calling.
        Triggers quantity_delivered update on order line items (BR-WF008-06).
        """
        if not self.actual_arrival:
            self.actual_arrival = timezone.now().date()
        self._apply_delivered_quantities()

    @transition(field=status, source=Status.ARRIVED, target=Status.DELIVERED)
    def mark_delivered(self):
        """Consignee confirms physical receipt."""

    @transition(field=status,
                source=[Status.SCHEDULED, Status.DISPATCHED, Status.IN_TRANSIT, Status.DELAYED],
                target=Status.CANCELLED)
    def cancel(self, reason=""):
        """Cancel the shipment."""
        if reason:
            self.cancellation_reason = reason

    def _apply_delivered_quantities(self):
        """
        Update quantity_delivered on each OrderLineItem based on this shipment's lines.
        Called on mark_arrived (BR-WF008-06).
        """
        for line in self.line_items.select_related("order_line"):
            if line.order_line_id:
                order_line = line.order_line
                order_line.quantity_delivered = min(
                    order_line.quantity_delivered + line.quantity_shipped,
                    order_line.quantity_ordered,
                )
                order_line.save(update_fields=["quantity_delivered"])


class ShipmentLineItem(models.Model):
    """
    One product line within a Shipment.
    BR-WF008-05: quantity_shipped ≤ remaining undelivered on the order line.
    """
    shipment         = models.ForeignKey(Shipment, on_delete=models.CASCADE,
                                         related_name="line_items")
    order_line       = models.ForeignKey("orders.OrderLineItem", null=True, blank=True,
                                         on_delete=models.SET_NULL,
                                         related_name="shipment_lines")
    product          = models.ForeignKey("catalogue.Product", on_delete=models.PROTECT,
                                         related_name="shipment_lines")
    quantity_shipped = models.PositiveIntegerField()
    unit_of_measure  = models.CharField(max_length=50, blank=True)
    batch_number     = models.CharField(max_length=100, blank=True,
                                        help_text="Manufacturer batch / lot number")
    expiry_date      = models.DateField(null=True, blank=True,
                                        help_text="Product expiry date from batch")
    line_number      = models.PositiveSmallIntegerField(default=0, editable=False)
    notes            = models.TextField(blank=True)

    class Meta:
        ordering = ["line_number", "pk"]
        verbose_name = "Shipment Line Item"
        verbose_name_plural = "Shipment Line Items"

    def __str__(self):
        return (f"{self.shipment.shipment_id} / L{self.line_number:02d} "
                f"— {self.product.product_id} × {self.quantity_shipped}")

    def clean(self):
        """BR-WF008-05: quantity_shipped ≤ remaining undelivered."""
        if self.order_line_id and self.quantity_shipped:
            ol = self.order_line
            remaining = ol.quantity_ordered - ol.quantity_delivered
            if self.quantity_shipped > remaining:
                raise ValidationError(
                    {"quantity_shipped": _(
                        "Quantity shipped (%(s)s) exceeds remaining undelivered (%(r)s). "
                        "(BR-WF008-05)"
                    ) % {"s": self.quantity_shipped, "r": remaining}}
                )

    def save(self, *args, **kwargs):
        if not self.unit_of_measure and self.product_id:
            self.unit_of_measure = self.product.unit_of_measure
        if not self.line_number:
            last = (ShipmentLineItem.objects
                    .filter(shipment=self.shipment)
                    .order_by("-line_number")
                    .values_list("line_number", flat=True)
                    .first())
            self.line_number = (last or 0) + 1
        super().save(*args, **kwargs)
