"""
appm/dashboard.py
-----------------
M13 — Dashboard & Reporting helpers.

Provides two functions:
  appm_dashboard_context(request)  — APPM back-office aggregations
  ms_dashboard_context(request)    — MS portal aggregations (scoped to user's MS)

Both return a dict that is merged into the admin index template context.
"""
from django.db.models import Count, Q


def appm_dashboard_context(request):
    """Compute pipeline summary for the APPM back-office index."""
    from orders.models import Order
    from shipments.models import Shipment
    from complaints.models import Complaint
    from receipts.models import InspectionReport

    # Order pipeline
    order_counts = {
        row["status"]: row["n"]
        for row in Order.objects.values("status").annotate(n=Count("id"))
    }

    # Shipment pipeline
    shipment_counts = {
        row["status"]: row["n"]
        for row in Shipment.objects.values("status").annotate(n=Count("id"))
    }

    # Complaints
    complaint_counts = {
        row["status"]: row["n"]
        for row in Complaint.objects.values("status").annotate(n=Count("id"))
    }

    # Inspections
    inspection_counts = {
        row["status"]: row["n"]
        for row in InspectionReport.objects.values("status").annotate(n=Count("id"))
    }

    return {
        "dashboard": {
            "orders": {
                "pending":       order_counts.get("PENDING", 0),
                "confirmed":     order_counts.get("CONFIRMED", 0),
                "in_fulfilment": order_counts.get("IN_FULFILMENT", 0),
                "completed":     order_counts.get("COMPLETED", 0),
                "cancelled":     order_counts.get("CANCELLED", 0),
                "total":         sum(order_counts.values()),
            },
            "shipments": {
                "scheduled":  shipment_counts.get("SCHEDULED", 0),
                "dispatched": shipment_counts.get("DISPATCHED", 0),
                "in_transit": shipment_counts.get("IN_TRANSIT", 0),
                "delayed":    shipment_counts.get("DELAYED", 0),
                "arrived":    shipment_counts.get("ARRIVED", 0),
                "delivered":  shipment_counts.get("DELIVERED", 0),
            },
            "complaints": {
                "open":               complaint_counts.get("OPEN", 0),
                "under_investigation": complaint_counts.get("UNDER_INVESTIGATION", 0),
                "escalated":          complaint_counts.get("ESCALATED", 0),
                "resolved":           complaint_counts.get("RESOLVED", 0),
                "closed":             complaint_counts.get("CLOSED", 0),
            },
            "inspections": {
                "submitted":   inspection_counts.get("SUBMITTED", 0),
                "passed":      inspection_counts.get("PASSED", 0),
                "failed":      inspection_counts.get("FAILED", 0),
                "conditional": inspection_counts.get("CONDITIONAL", 0),
            },
        }
    }


def ms_dashboard_context(request):
    """Compute pipeline summary for the MS portal index (own MS only)."""
    ms = getattr(request.user, "member_state", None)
    if ms is None:
        return {}

    from orders.models import Order
    from shipments.models import Shipment
    from complaints.models import Complaint
    from notifications.models import Notification

    order_counts = {
        row["status"]: row["n"]
        for row in Order.objects.filter(member_state=ms)
                                .values("status").annotate(n=Count("id"))
    }

    shipment_counts = {
        row["status"]: row["n"]
        for row in Shipment.objects.filter(member_state=ms)
                                   .values("status").annotate(n=Count("id"))
    }

    complaint_counts = {
        row["status"]: row["n"]
        for row in Complaint.objects.filter(member_state=ms)
                                    .values("status").annotate(n=Count("id"))
    }

    unread_notifications = Notification.objects.filter(
        recipient=request.user, is_read=False
    ).count()

    return {
        "dashboard": {
            "orders": {
                "pending":       order_counts.get("PENDING", 0),
                "confirmed":     order_counts.get("CONFIRMED", 0),
                "in_fulfilment": order_counts.get("IN_FULFILMENT", 0),
                "completed":     order_counts.get("COMPLETED", 0),
                "total":         sum(order_counts.values()),
            },
            "shipments": {
                "in_transit": shipment_counts.get("IN_TRANSIT", 0),
                "delayed":    shipment_counts.get("DELAYED", 0),
                "arrived":    shipment_counts.get("ARRIVED", 0),
                "delivered":  shipment_counts.get("DELIVERED", 0),
            },
            "complaints": {
                "open":     complaint_counts.get("OPEN", 0),
                "resolved": complaint_counts.get("RESOLVED", 0),
                "total":    sum(complaint_counts.values()),
            },
            "unread_notifications": unread_notifications,
        }
    }
