"""
notifications/signals.py
------------------------
Signal handlers that create Notification records on key FSM transitions.

Signals connected in NotificationsConfig.ready() (apps.py).

Covered events:
  - Order confirmed          → notify MS procurement officers
  - Order cancelled          → notify MS procurement officers
  - Shipment dispatched      → notify MS procurement officers + consignees
  - Shipment arrived         → notify MS consignees
  - Shipment delayed         → notify MS procurement officers + consignees
  - Inspection failed        → notify MS QA + APPM QA officers
  - Complaint opened         → notify APPM CS officers
  - Complaint resolved       → notify MS complaint submitter
"""
from __future__ import annotations

from django.db.models.signals import post_save
from django.dispatch import receiver


# ── Helper ────────────────────────────────────────────────────────

def _notify(recipient, notification_type: str, subject: str, message: str,
            entity_type: str = "", entity_id: str = "", entity_ref: str = ""):
    """Create one Notification record.  Import deferred to avoid circular refs."""
    from .models import Notification
    if recipient is None:
        return
    Notification.objects.create(
        recipient=recipient,
        notification_type=notification_type,
        subject=subject,
        message=message,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id else "",
        entity_ref=entity_ref,
        channel=Notification.Channel.BOTH,
    )


def _notify_ms_group(member_state, group_name: str, **kwargs):
    """Notify all users in *group_name* belonging to *member_state*."""
    from members.models import User
    users = User.objects.filter(
        member_state=member_state,
        groups__name=group_name,
        is_active=True,
    )
    for user in users:
        _notify(user, **kwargs)


def _notify_appm_group(group_name: str, **kwargs):
    """Notify all APPM staff in *group_name*."""
    from members.models import User
    users = User.objects.filter(
        groups__name=group_name,
        is_appm_staff=True,
        is_active=True,
    )
    for user in users:
        _notify(user, **kwargs)


# ── Order signals ─────────────────────────────────────────────────

@receiver(post_save, sender="orders.Order")
def on_order_status_change(sender, instance, created, **kwargs):
    if created:
        return
    status = instance.status
    if status == "CONFIRMED":
        _notify_ms_group(
            instance.member_state, "ms_procurement",
            notification_type="ORDER_CONFIRMED",
            subject=f"Order {instance.order_id} confirmed",
            message=(f"Your order {instance.order_id} has been confirmed by APPM "
                     f"and is now pending fulfilment."),
            entity_type="Order", entity_id=instance.pk,
            entity_ref=instance.order_id,
        )
    elif status == "CANCELLED":
        _notify_ms_group(
            instance.member_state, "ms_procurement",
            notification_type="ORDER_CANCELLED",
            subject=f"Order {instance.order_id} cancelled",
            message=(f"Order {instance.order_id} has been cancelled. "
                     f"Reason: {instance.cancellation_reason or 'Not specified'}."),
            entity_type="Order", entity_id=instance.pk,
            entity_ref=instance.order_id,
        )


# ── Shipment signals ──────────────────────────────────────────────

@receiver(post_save, sender="shipments.Shipment")
def on_shipment_status_change(sender, instance, created, **kwargs):
    if created:
        return
    status = instance.status
    ms = instance.member_state
    ref = instance.shipment_id

    if status == "DISPATCHED":
        for group in ("ms_procurement", "ms_consignee"):
            _notify_ms_group(
                ms, group,
                notification_type="SHIPMENT_DISPATCHED",
                subject=f"Shipment {ref} dispatched",
                message=(f"Shipment {ref} for order {instance.order.order_id} "
                         f"has been dispatched and is on its way."),
                entity_type="Shipment", entity_id=instance.pk, entity_ref=ref,
            )
    elif status == "ARRIVED":
        _notify_ms_group(
            ms, "ms_consignee",
            notification_type="SHIPMENT_ARRIVED",
            subject=f"Shipment {ref} arrived",
            message=(f"Shipment {ref} has arrived at destination. "
                     f"Please confirm receipt as soon as possible."),
            entity_type="Shipment", entity_id=instance.pk, entity_ref=ref,
        )
    elif status == "DELAYED":
        for group in ("ms_procurement", "ms_consignee"):
            _notify_ms_group(
                ms, group,
                notification_type="SHIPMENT_DELAYED",
                subject=f"Shipment {ref} delayed",
                message=(f"Shipment {ref} has been flagged as delayed. "
                         f"Reason: {instance.delay_reason or 'Under investigation'}."),
                entity_type="Shipment", entity_id=instance.pk, entity_ref=ref,
            )


# ── Inspection signals ────────────────────────────────────────────

@receiver(post_save, sender="receipts.InspectionReport")
def on_inspection_status_change(sender, instance, created, **kwargs):
    if created:
        return
    if instance.status == "FAILED":
        ref = instance.inspection_id
        _notify_ms_group(
            instance.member_state, "ms_qa",
            notification_type="INSPECTION_FAILED",
            subject=f"Inspection {ref} failed",
            message=(f"Inspection report {ref} has been marked FAILED. "
                     f"Non-conformance: {instance.non_conformance_notes or 'See report'}."),
            entity_type="InspectionReport", entity_id=instance.pk, entity_ref=ref,
        )
        _notify_appm_group(
            "appm_qa",
            notification_type="INSPECTION_FAILED",
            subject=f"Inspection {ref} failed — action required",
            message=(f"Inspection {ref} for member state "
                     f"{instance.member_state} has failed. Please review."),
            entity_type="InspectionReport", entity_id=instance.pk, entity_ref=ref,
        )


# ── Complaint signals ─────────────────────────────────────────────

@receiver(post_save, sender="complaints.Complaint")
def on_complaint_status_change(sender, instance, created, **kwargs):
    ref = instance.complaint_id
    if created:
        _notify_appm_group(
            "appm_cs",
            notification_type="COMPLAINT_OPENED",
            subject=f"New complaint {ref} submitted",
            message=(f"Member state {instance.member_state} has submitted "
                     f"complaint {ref}: {instance.title}."),
            entity_type="Complaint", entity_id=instance.pk, entity_ref=ref,
        )
        return
    if instance.status == "RESOLVED" and instance.submitted_by:
        _notify(
            instance.submitted_by,
            notification_type="COMPLAINT_RESOLVED",
            subject=f"Complaint {ref} resolved",
            message=(f"Your complaint {ref} has been resolved. "
                     f"Resolution: {instance.resolution_notes or 'See complaint details'}."),
            entity_type="Complaint", entity_id=instance.pk, entity_ref=ref,
        )
