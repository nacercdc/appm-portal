"""
shipments/admin.py
------------------
M08 — Shipment & Delivery Tracking admin registrations.

APPM back-office (/admin/):
  ShipmentAdmin         — logistics team manages full shipment lifecycle
  ShipmentLineItemAdmin — read-only audit view

MS portal (/portal/):
  ShipmentMSAdmin — MS read-only view of shipments for own orders

Business rules enforced here:
  BR-WF008-01  Shipment only for CONFIRMED/IN_FULFILMENT order (validated in save_model)
  BR-WF008-02  Only appm_logistics group may dispatch / update status
  BR-WF008-03  Dispatch requires ≥1 line item
  BR-WF008-04  actual_arrival required before ARRIVED transition
"""
from django.contrib import admin, messages
from django.utils.html import format_html

from appm.admin_sites import appm_admin, ms_portal
from .models import Shipment, ShipmentLineItem


# ── Shared inline ────────────────────────────────────────────────

class ShipmentLineItemInline(admin.TabularInline):
    model = ShipmentLineItem
    extra = 1
    fields = ["product", "order_line", "quantity_shipped",
              "unit_of_measure", "batch_number", "expiry_date", "notes"]


class ShipmentLineItemReadOnlyInline(admin.TabularInline):
    model = ShipmentLineItem
    extra = 0
    fields = ["line_number", "product", "quantity_shipped",
              "unit_of_measure", "batch_number", "expiry_date"]
    readonly_fields = ["line_number", "product", "quantity_shipped",
                       "unit_of_measure", "batch_number", "expiry_date"]
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


# ── APPM back-office ─────────────────────────────────────────────

@admin.register(Shipment, site=appm_admin)
class ShipmentAdmin(admin.ModelAdmin):
    list_display   = ["shipment_id", "order", "member_state", "status",
                      "carrier", "estimated_arrival", "actual_arrival"]
    list_filter    = ["status", "member_state"]
    search_fields  = ["shipment_id", "order__order_id", "tracking_reference", "carrier"]
    readonly_fields = ["shipment_id", "status", "actual_dispatch_date",
                       "created_at", "updated_at"]
    fieldsets = [
        ("Reference", {"fields": ["shipment_id", "status", "order", "member_state"]}),
        ("Logistics", {"fields": [
            "carrier", "tracking_reference", "incoterms",
            "origin_country", "destination_port",
        ]}),
        ("Schedule", {"fields": [
            "scheduled_dispatch_date", "actual_dispatch_date",
            "estimated_arrival", "actual_arrival",
        ]}),
        ("Issues", {"fields": ["delay_reason", "cancellation_reason"],
                    "classes": ["collapse"]}),
        ("Notes", {"fields": ["notes", "created_by"]}),
        ("Audit", {"fields": ["created_at", "updated_at"], "classes": ["collapse"]}),
    ]
    inlines = [ShipmentLineItemInline]
    actions = [
        "dispatch_action",
        "mark_in_transit_action",
        "mark_delayed_action",
        "resume_action",
        "mark_arrived_action",
        "mark_delivered_action",
        "cancel_action",
    ]

    def _logistics_check(self, request):
        return (request.user.groups.filter(name="appm_logistics").exists()
                or request.user.is_superuser)

    @admin.action(description="🚚 Dispatch shipment (SCHEDULED → DISPATCHED)")
    def dispatch_action(self, request, queryset):
        if not self._logistics_check(request):
            self.message_user(request, "Only APPM Logistics may dispatch shipments (BR-WF008-02).",
                              messages.ERROR)
            return
        updated, skipped = 0, 0
        for shp in queryset.filter(status=Shipment.Status.SCHEDULED):
            if not shp.line_items.exists():
                self.message_user(request,
                                  f"{shp.shipment_id}: must have ≥1 line item before dispatch (BR-WF008-03).",
                                  messages.ERROR)
                skipped += 1
                continue
            shp.dispatch()
            shp.save()
            updated += 1
        if updated:
            self.message_user(request, f"{updated} shipment(s) dispatched.", messages.SUCCESS)

    @admin.action(description="🛳 Mark in transit (DISPATCHED → IN_TRANSIT)")
    def mark_in_transit_action(self, request, queryset):
        if not self._logistics_check(request):
            self.message_user(request, "Only APPM Logistics may update shipment status (BR-WF008-02).",
                              messages.ERROR)
            return
        updated = 0
        for shp in queryset.filter(status=Shipment.Status.DISPATCHED):
            shp.mark_in_transit()
            shp.save()
            updated += 1
        self.message_user(request, f"{updated} shipment(s) marked in transit.", messages.SUCCESS)

    @admin.action(description="⚠️ Mark delayed")
    def mark_delayed_action(self, request, queryset):
        if not self._logistics_check(request):
            self.message_user(request, "Only APPM Logistics may update shipment status (BR-WF008-02).",
                              messages.ERROR)
            return
        updated = 0
        for shp in queryset.filter(
            status__in=[Shipment.Status.DISPATCHED, Shipment.Status.IN_TRANSIT]
        ):
            shp.mark_delayed(reason="Flagged via admin action — update delay reason.")
            shp.save()
            updated += 1
        self.message_user(request, f"{updated} shipment(s) marked delayed.", messages.WARNING)

    @admin.action(description="▶️ Resume delayed shipment (DELAYED → IN_TRANSIT)")
    def resume_action(self, request, queryset):
        if not self._logistics_check(request):
            self.message_user(request, "Only APPM Logistics may update shipment status (BR-WF008-02).",
                              messages.ERROR)
            return
        updated = 0
        for shp in queryset.filter(status=Shipment.Status.DELAYED):
            shp.resume()
            shp.save()
            updated += 1
        self.message_user(request, f"{updated} shipment(s) resumed.", messages.SUCCESS)

    @admin.action(description="📦 Mark arrived (IN_TRANSIT/DELAYED → ARRIVED)")
    def mark_arrived_action(self, request, queryset):
        if not self._logistics_check(request):
            self.message_user(request, "Only APPM Logistics may update shipment status (BR-WF008-02).",
                              messages.ERROR)
            return
        updated, skipped = 0, 0
        for shp in queryset.filter(
            status__in=[Shipment.Status.IN_TRANSIT, Shipment.Status.DELAYED]
        ):
            if not shp.actual_arrival:
                self.message_user(
                    request,
                    f"{shp.shipment_id}: set actual_arrival date before marking arrived (BR-WF008-04).",
                    messages.ERROR,
                )
                skipped += 1
                continue
            shp.mark_arrived()
            shp.save()
            updated += 1
        if updated:
            self.message_user(request, f"{updated} shipment(s) marked arrived.", messages.SUCCESS)

    @admin.action(description="✅ Mark delivered (ARRIVED → DELIVERED)")
    def mark_delivered_action(self, request, queryset):
        if not self._logistics_check(request):
            self.message_user(request, "Only APPM Logistics may update shipment status (BR-WF008-02).",
                              messages.ERROR)
            return
        updated = 0
        for shp in queryset.filter(status=Shipment.Status.ARRIVED):
            shp.mark_delivered()
            shp.save()
            updated += 1
        self.message_user(request, f"{updated} shipment(s) marked delivered.", messages.SUCCESS)

    @admin.action(description="🚫 Cancel shipment")
    def cancel_action(self, request, queryset):
        if not self._logistics_check(request):
            self.message_user(request, "Only APPM Logistics may cancel shipments (BR-WF008-02).",
                              messages.ERROR)
            return
        updated = 0
        for shp in queryset.filter(
            status__in=[Shipment.Status.SCHEDULED, Shipment.Status.DISPATCHED,
                        Shipment.Status.IN_TRANSIT, Shipment.Status.DELAYED]
        ):
            shp.cancel(reason="Cancelled via admin action.")
            shp.save()
            updated += 1
        self.message_user(request, f"{updated} shipment(s) cancelled.", messages.SUCCESS)


@admin.register(ShipmentLineItem, site=appm_admin)
class ShipmentLineItemAdmin(admin.ModelAdmin):
    list_display  = ["shipment", "line_number", "product", "quantity_shipped",
                     "batch_number", "expiry_date"]
    list_filter   = ["shipment__status"]
    search_fields = ["shipment__shipment_id", "product__name", "batch_number"]
    readonly_fields = [f.name for f in ShipmentLineItem._meta.get_fields()
                       if hasattr(f, "name") and f.name not in ("id",)]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


# ── MS portal ────────────────────────────────────────────────────

@admin.register(Shipment, site=ms_portal)
class ShipmentMSAdmin(admin.ModelAdmin):
    list_display   = ["shipment_id", "order", "status_badge", "carrier",
                      "estimated_arrival", "actual_arrival"]
    list_filter    = ["status"]
    search_fields  = ["shipment_id", "order__order_id", "tracking_reference"]
    readonly_fields = [f.name for f in Shipment._meta.get_fields()
                       if hasattr(f, "name") and f.name not in ("id",)]
    inlines = [ShipmentLineItemReadOnlyInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if hasattr(request.user, "member_state") and request.user.member_state:
            return qs.filter(member_state=request.user.member_state)
        return qs.none()

    @admin.display(description="Status")
    def status_badge(self, obj):
        colours = {
            "SCHEDULED":  "#6c757d",
            "DISPATCHED": "#0d6efd",
            "IN_TRANSIT": "#6610f2",
            "DELAYED":    "#dc3545",
            "ARRIVED":    "#fd7e14",
            "DELIVERED":  "#198754",
            "CANCELLED":  "#6c757d",
        }
        colour = colours.get(obj.status, "#6c757d")
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;'
            'border-radius:4px;font-size:0.8em">{}</span>',
            colour, obj.get_status_display()
        )
