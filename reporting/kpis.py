"""
reporting/kpis.py
------------------
KPI computation engine.

Usage:
  from reporting.kpis import compute_kpi, REGISTRY

  result = compute_kpi("order_fulfilment_rate")
  result = compute_kpi("complaint_resolution_rate", member_state=ms)

Registry: formula_key → callable(member_state=None) → Decimal | None

All functions return a Decimal or None (if insufficient data).
Scope: pass a MemberState instance to restrict to that MS; None = global.
"""
from decimal import Decimal, ROUND_HALF_UP


def _d(value, places=2):
    """Round a float/Decimal to `places` decimal places."""
    if value is None:
        return None
    quantize_str = Decimal("0." + "0" * places)
    return Decimal(str(value)).quantize(quantize_str, rounding=ROUND_HALF_UP)


# ── Helpers ───────────────────────────────────────────────────────

def _order_qs(member_state=None):
    from orders.models import Order
    qs = Order.objects.all()
    if member_state:
        qs = qs.filter(member_state=member_state)
    return qs


def _complaint_qs(member_state=None):
    from complaints.models import Complaint
    qs = Complaint.objects.all()
    if member_state:
        qs = qs.filter(member_state=member_state)
    return qs


def _shipment_qs(member_state=None):
    from shipments.models import Shipment
    if member_state:
        return Shipment.objects.filter(order__member_state=member_state)
    return Shipment.objects.all()


def _inspection_qs(member_state=None):
    from receipts.models import InspectionReport
    if member_state:
        return InspectionReport.objects.filter(
            receipt_note__order__member_state=member_state)
    return InspectionReport.objects.all()


# ── ORDER & FULFILMENT ────────────────────────────────────────────

def order_fulfilment_rate(member_state=None):
    """
    Orders with status DELIVERED / total confirmed orders × 100.
    Target: ≥ 95%.
    """
    qs = _order_qs(member_state)
    total = qs.filter(status__in=["CONFIRMED", "DELIVERED",
                                   "PARTIALLY_DELIVERED"]).count()
    if not total:
        return None
    delivered = qs.filter(status="DELIVERED").count()
    return _d(delivered / total * 100)


def inquiry_to_order_conversion_rate(member_state=None):
    """
    Orders created / inquiries submitted × 100.
    Target: ≥ 70%.
    """
    from inquiries.models import Inquiry
    from orders.models import Order
    inq_qs = Inquiry.objects.all()
    ord_qs = Order.objects.all()
    if member_state:
        inq_qs = inq_qs.filter(member_state=member_state)
        ord_qs = ord_qs.filter(member_state=member_state)
    total_inq = inq_qs.filter(status__in=[
        "SUBMITTED", "UNDER_REVIEW", "ACCEPTED", "REJECTED"]).count()
    if not total_inq:
        return None
    return _d(ord_qs.count() / total_inq * 100)


def order_to_delivery_cycle_time(member_state=None):
    """
    Average days from order created_at to shipment arrived_at.
    Target: ≤ 90 days. (lower is better)
    """
    from django.db.models import Avg, F, ExpressionWrapper, DurationField
    from shipments.models import Shipment
    qs = Shipment.objects.filter(
        status="ARRIVED", actual_arrival__isnull=False
    ).select_related("order")
    if member_state:
        qs = qs.filter(order__member_state=member_state)
    result = qs.annotate(
        cycle=ExpressionWrapper(
            F("actual_arrival") - F("order__created_at"),
            output_field=DurationField(),
        )
    ).aggregate(avg_cycle=Avg("cycle"))["avg_cycle"]
    if result is None:
        return None
    return _d(result.days)


# ── QUALITY & INSPECTION ─────────────────────────────────────────

def inspection_pass_rate(member_state=None):
    """
    PASSED inspections / total completed inspections × 100.
    Target: ≥ 90%.
    """
    qs = _inspection_qs(member_state)
    total = qs.filter(status__in=["PASSED", "FAILED"]).count()
    if not total:
        return None
    passed = qs.filter(status="PASSED").count()
    return _d(passed / total * 100)


def complaint_resolution_rate(member_state=None):
    """
    CLOSED complaints / total complaints × 100.
    Target: ≥ 80%.
    """
    qs = _complaint_qs(member_state)
    total = qs.count()
    if not total:
        return None
    closed = qs.filter(status="CLOSED").count()
    return _d(closed / total * 100)


def complaint_resolution_time(member_state=None):
    """
    Average days from complaint created_at to updated_at where status=CLOSED.
    Target: ≤ 30 days. (lower is better)
    """
    from django.db.models import Avg, F, ExpressionWrapper, DurationField
    qs = _complaint_qs(member_state).filter(status="CLOSED")
    result = qs.annotate(
        resolution_time=ExpressionWrapper(
            F("updated_at") - F("created_at"),
            output_field=DurationField(),
        )
    ).aggregate(avg=Avg("resolution_time"))["avg"]
    if result is None:
        return None
    return _d(result.days)


# ── SHIPMENT & LOGISTICS ─────────────────────────────────────────

def shipment_on_time_rate(member_state=None):
    """
    Shipments arrived on or before expected_delivery_date /
    total arrived shipments × 100.
    Target: ≥ 85%.
    """
    from django.db.models import F, Q
    qs = _shipment_qs(member_state).filter(
        status="ARRIVED",
        actual_arrival__isnull=False,
        estimated_arrival__isnull=False,
    )
    total = qs.count()
    if not total:
        return None
    on_time = qs.filter(
        actual_arrival__lte=F("estimated_arrival")
    ).count()
    return _d(on_time / total * 100)


def shipment_delay_rate(member_state=None):
    """
    Shipments with status DELAYED / total active shipments × 100.
    Target: ≤ 10%. (lower is better)
    """
    qs = _shipment_qs(member_state)
    total = qs.filter(status__in=[
        "SCHEDULED", "DISPATCHED", "IN_TRANSIT",
        "ARRIVED", "DELAYED"]).count()
    if not total:
        return None
    delayed = qs.filter(status="DELAYED").count()
    return _d(delayed / total * 100)


def average_transit_time(member_state=None):
    """
    Average days from dispatched_at to arrived_at for completed shipments.
    Target: ≤ 21 days. (lower is better)
    """
    from django.db.models import Avg, F, ExpressionWrapper, DurationField
    qs = _shipment_qs(member_state).filter(
        status="ARRIVED",
        actual_dispatch_date__isnull=False,
        actual_arrival__isnull=False,
    )
    result = qs.annotate(
        transit=ExpressionWrapper(
            F("actual_arrival") - F("actual_dispatch_date"),
            output_field=DurationField(),
        )
    ).aggregate(avg=Avg("transit"))["avg"]
    if result is None:
        return None
    return _d(result.days)


# ── FUNDING & PLANNING ────────────────────────────────────────────

def funding_utilisation_rate(member_state=None):
    """
    Total committed_amount across active funding sources /
    total_amount of those sources × 100.
    Target: ≥ 60%.
    """
    from django.db.models import Sum
    from funding.models import FundingSource
    qs = FundingSource.objects.filter(status="ACTIVE")
    totals = qs.aggregate(
        total=Sum("total_amount"),
    )["total"] or Decimal("0")
    if not totals:
        return None
    from funding.models import FundingAllocation
    alloc_qs = FundingAllocation.objects.filter(funding_source__status="ACTIVE")
    if member_state:
        alloc_qs = alloc_qs.filter(order__member_state=member_state)
    committed = alloc_qs.aggregate(
        c=Sum("committed_amount"))["c"] or Decimal("0")
    return _d(committed / totals * 100)


def plan_to_inquiry_conversion_rate(member_state=None):
    """
    Converted plan items / total plan items × 100.
    Target: ≥ 75%.
    """
    from django.db.models import Count, Q
    from planning.models import ProcurementPlanItem
    qs = ProcurementPlanItem.objects.all()
    if member_state:
        qs = qs.filter(plan__member_state=member_state)
    total = qs.count()
    if not total:
        return None
    converted = qs.filter(inquiry_line_item__isnull=False).count()
    return _d(converted / total * 100)


# ── Registry ──────────────────────────────────────────────────────

REGISTRY = {
    # Order & Fulfilment
    "order_fulfilment_rate":             order_fulfilment_rate,
    "inquiry_to_order_conversion_rate":  inquiry_to_order_conversion_rate,
    "order_to_delivery_cycle_time":      order_to_delivery_cycle_time,
    # Quality & Inspection
    "inspection_pass_rate":              inspection_pass_rate,
    "complaint_resolution_rate":         complaint_resolution_rate,
    "complaint_resolution_time":         complaint_resolution_time,
    # Shipment & Logistics
    "shipment_on_time_rate":             shipment_on_time_rate,
    "shipment_delay_rate":               shipment_delay_rate,
    "average_transit_time":              average_transit_time,
    # Funding & Planning
    "funding_utilisation_rate":          funding_utilisation_rate,
    "plan_to_inquiry_conversion_rate":   plan_to_inquiry_conversion_rate,
}


def compute_kpi(formula_key, member_state=None):
    """
    Compute a KPI by formula_key.
    Returns Decimal or None.
    Raises KeyError if formula_key is not registered.
    """
    fn = REGISTRY[formula_key]
    return fn(member_state=member_state)


def compute_all(member_state=None):
    """
    Compute all registered KPIs.
    Returns dict: formula_key → Decimal | None.
    """
    return {key: fn(member_state=member_state) for key, fn in REGISTRY.items()}


def snapshot_all(member_state=None, period_label=""):
    """
    Compute all active KPIs and save KPISnapshot records.
    Returns list of created KPISnapshot PKs.
    """
    from reporting.models import KPIDefinition, KPISnapshot
    from django.utils import timezone

    created_pks = []
    period = period_label or timezone.now().strftime("%Y-%m")

    for kpi_def in KPIDefinition.objects.filter(is_active=True):
        key = kpi_def.formula_key
        if key not in REGISTRY:
            continue
        try:
            value = compute_kpi(key, member_state=member_state)
        except Exception:
            value = None
        if value is None:
            continue
        snap = KPISnapshot.objects.create(
            kpi=kpi_def,
            member_state=member_state,
            value=value,
            period_label=period,
        )
        created_pks.append(snap.pk)
    return created_pks
