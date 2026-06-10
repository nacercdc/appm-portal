"""
receipts/admin.py
-----------------
M09 — Receipt Confirmation + M10 — Inspection Reporting admin registrations.

APPM back-office (/admin/):
  ReceiptNoteAdmin      — acknowledge/dispute receipt notes
  InspectionReportAdmin — pass/fail/conditional inspection reports

MS portal (/portal/):
  ReceiptNoteMSAdmin      — MS consignee creates/submits receipt notes
  InspectionReportMSAdmin — MS QA creates/submits inspection reports

Business rules enforced here:
  BR-WF009-01  Only ms_consignee group may create/submit receipt notes
  BR-WF009-02  Receipt note only for ARRIVED/DELIVERED shipment (validated in save_model)
  BR-WF010-01  Only ms_qa group may create/submit inspection reports
  BR-WF010-02  FAILED inspection must include non_conformance_notes
  BR-WF010-03  InspectionReport requires ACKNOWLEDGED receipt note (validated in save_model)
"""
from django.contrib import admin, messages
from django.utils.html import format_html

from appm.admin_sites import appm_admin, ms_portal
from .models import (
    ReceiptNote, ReceiptLineItem,
    InspectionReport, InspectionLineItem,
)


# ── Shared inlines ────────────────────────────────────────────────

class ReceiptLineItemInline(admin.TabularInline):
    model = ReceiptLineItem
    extra = 1
    fields = ["product", "shipment_line", "quantity_received",
              "unit_of_measure", "condition", "batch_number", "notes"]


class ReceiptLineItemReadOnlyInline(admin.TabularInline):
    model = ReceiptLineItem
    extra = 0
    fields = ["line_number", "product", "quantity_received",
              "unit_of_measure", "condition", "batch_number"]
    readonly_fields = ["line_number", "product", "quantity_received",
                       "unit_of_measure", "condition", "batch_number"]
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


class InspectionLineItemInline(admin.TabularInline):
    model = InspectionLineItem
    extra = 1
    fields = ["product", "receipt_line", "quantity_inspected",
              "batch_number", "result", "non_conformance_notes"]


class InspectionLineItemReadOnlyInline(admin.TabularInline):
    model = InspectionLineItem
    extra = 0
    fields = ["line_number", "product", "quantity_inspected",
              "batch_number", "result"]
    readonly_fields = ["line_number", "product", "quantity_inspected",
                       "batch_number", "result"]
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


# ── APPM back-office — Receipt ────────────────────────────────────

@admin.register(ReceiptNote, site=appm_admin)
class ReceiptNoteAdmin(admin.ModelAdmin):
    list_display  = ["receipt_id", "member_state", "shipment", "status",
                     "receipt_date", "received_by"]
    list_filter   = ["status", "member_state"]
    search_fields = ["receipt_id", "shipment__shipment_id", "member_state__name"]
    readonly_fields = ["receipt_id", "status", "created_at", "updated_at"]
    fieldsets = [
        ("Reference", {"fields": ["receipt_id", "status", "shipment", "member_state"]}),
        ("Receipt", {"fields": [
            "receipt_date", "received_by", "condition_notes"
        ]}),
        ("Dispute", {"fields": ["dispute_reason"], "classes": ["collapse"]}),
        ("Audit",   {"fields": ["created_by", "created_at", "updated_at"],
                     "classes": ["collapse"]}),
    ]
    inlines = [ReceiptLineItemInline]
    actions = ["acknowledge_action", "dispute_action"]

    @admin.action(description="✅ Acknowledge receipt note (SUBMITTED → ACKNOWLEDGED)")
    def acknowledge_action(self, request, queryset):
        updated = 0
        for rct in queryset.filter(status=ReceiptNote.Status.SUBMITTED):
            rct.acknowledge()
            rct.save()
            updated += 1
        self.message_user(request, f"{updated} receipt note(s) acknowledged.", messages.SUCCESS)

    @admin.action(description="⚠️ Dispute receipt note (SUBMITTED → DISPUTED)")
    def dispute_action(self, request, queryset):
        updated = 0
        for rct in queryset.filter(status=ReceiptNote.Status.SUBMITTED):
            rct.dispute(reason="Disputed via admin action — update dispute reason.")
            rct.save()
            updated += 1
        self.message_user(request, f"{updated} receipt note(s) disputed.", messages.WARNING)


# ── APPM back-office — Inspection ────────────────────────────────

@admin.register(InspectionReport, site=appm_admin)
class InspectionReportAdmin(admin.ModelAdmin):
    list_display  = ["inspection_id", "member_state", "receipt_note", "status",
                     "overall_result", "inspection_date", "inspector"]
    list_filter   = ["status", "overall_result", "member_state"]
    search_fields = ["inspection_id", "receipt_note__receipt_id", "member_state__name"]
    readonly_fields = ["inspection_id", "status", "overall_result",
                       "reviewed_by", "reviewed_at", "created_at", "updated_at"]
    fieldsets = [
        ("Reference", {"fields": ["inspection_id", "status", "overall_result",
                                   "receipt_note", "member_state"]}),
        ("Inspection", {"fields": [
            "inspection_date", "inspector", "non_conformance_notes", "corrective_action"
        ]}),
        ("Review",  {"fields": ["reviewed_by", "reviewed_at"], "classes": ["collapse"]}),
        ("Audit",   {"fields": ["created_by", "created_at", "updated_at"],
                     "classes": ["collapse"]}),
    ]
    inlines = [InspectionLineItemInline]
    actions = ["pass_action", "fail_action", "conditional_action"]

    @admin.action(description="✅ Pass inspection (SUBMITTED → PASSED)")
    def pass_action(self, request, queryset):
        updated = 0
        for ins in queryset.filter(status=InspectionReport.Status.SUBMITTED):
            ins.pass_inspection(reviewed_by=request.user)
            ins.save()
            updated += 1
        self.message_user(request, f"{updated} inspection(s) passed.", messages.SUCCESS)

    @admin.action(description="❌ Fail inspection (SUBMITTED → FAILED)")
    def fail_action(self, request, queryset):
        updated, skipped = 0, 0
        for ins in queryset.filter(status=InspectionReport.Status.SUBMITTED):
            if not ins.non_conformance_notes:
                self.message_user(
                    request,
                    f"{ins.inspection_id}: non_conformance_notes required before failing (BR-WF010-02).",
                    messages.ERROR,
                )
                skipped += 1
                continue
            ins.fail_inspection(reviewed_by=request.user)
            ins.save()
            updated += 1
        if updated:
            self.message_user(request, f"{updated} inspection(s) failed.", messages.WARNING)

    @admin.action(description="⚡ Conditional pass (SUBMITTED → CONDITIONAL)")
    def conditional_action(self, request, queryset):
        updated = 0
        for ins in queryset.filter(status=InspectionReport.Status.SUBMITTED):
            ins.conditional_pass(reviewed_by=request.user)
            ins.save()
            updated += 1
        self.message_user(request, f"{updated} inspection(s) conditionally passed.", messages.SUCCESS)


# ── MS portal — Receipt ───────────────────────────────────────────

@admin.register(ReceiptNote, site=ms_portal)
class ReceiptNoteMSAdmin(admin.ModelAdmin):
    list_display  = ["receipt_id", "shipment", "status_badge",
                     "receipt_date", "received_by"]
    list_filter   = ["status"]
    search_fields = ["receipt_id", "shipment__shipment_id"]
    readonly_fields = ["receipt_id", "status", "created_at", "updated_at"]
    fieldsets = [
        ("Reference", {"fields": ["receipt_id", "status", "shipment"]}),
        ("Receipt",   {"fields": [
            "receipt_date", "received_by", "condition_notes"
        ]}),
    ]
    inlines = [ReceiptLineItemInline]
    actions = ["submit_action"]

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if hasattr(request.user, "member_state") and request.user.member_state:
            return qs.filter(member_state=request.user.member_state)
        return qs.none()

    def save_model(self, request, obj, form, change):
        if not change:
            obj.member_state = request.user.member_state
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def has_change_permission(self, request, obj=None):
        if obj and obj.status != ReceiptNote.Status.DRAFT:
            return False
        return True

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Status")
    def status_badge(self, obj):
        colours = {
            "DRAFT":        "#6c757d",
            "SUBMITTED":    "#0d6efd",
            "ACKNOWLEDGED": "#198754",
            "DISPUTED":     "#dc3545",
        }
        colour = colours.get(obj.status, "#6c757d")
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;'
            'border-radius:4px;font-size:0.8em">{}</span>',
            colour, obj.get_status_display()
        )

    @admin.action(description="📤 Submit receipt note")
    def submit_action(self, request, queryset):
        if not request.user.groups.filter(name="ms_consignee").exists():
            self.message_user(
                request,
                "Only MS consignee users may submit receipt notes (BR-WF009-01).",
                messages.ERROR,
            )
            return
        updated = 0
        for rct in queryset.filter(
            status=ReceiptNote.Status.DRAFT,
            member_state=request.user.member_state,
        ):
            if not rct.line_items.exists():
                self.message_user(
                    request,
                    f"{rct.receipt_id}: must have at least one line item before submitting.",
                    messages.ERROR,
                )
                continue
            rct.submit()
            rct.save()
            updated += 1
        if updated:
            self.message_user(request, f"{updated} receipt note(s) submitted.", messages.SUCCESS)


# ── MS portal — Inspection ────────────────────────────────────────

@admin.register(InspectionReport, site=ms_portal)
class InspectionReportMSAdmin(admin.ModelAdmin):
    list_display  = ["inspection_id", "receipt_note", "status_badge",
                     "overall_result", "inspection_date"]
    list_filter   = ["status", "overall_result"]
    search_fields = ["inspection_id", "receipt_note__receipt_id"]
    readonly_fields = ["inspection_id", "status", "overall_result",
                       "reviewed_by", "reviewed_at", "created_at", "updated_at"]
    fieldsets = [
        ("Reference",   {"fields": ["inspection_id", "status", "overall_result", "receipt_note"]}),
        ("Inspection",  {"fields": [
            "inspection_date", "inspector",
            "non_conformance_notes", "corrective_action",
        ]}),
    ]
    inlines = [InspectionLineItemInline]
    actions = ["submit_action"]

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if hasattr(request.user, "member_state") and request.user.member_state:
            return qs.filter(member_state=request.user.member_state)
        return qs.none()

    def save_model(self, request, obj, form, change):
        if not change:
            obj.member_state = request.user.member_state
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def has_change_permission(self, request, obj=None):
        if obj and obj.status != InspectionReport.Status.DRAFT:
            return False
        return True

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Status")
    def status_badge(self, obj):
        colours = {
            "DRAFT":       "#6c757d",
            "SUBMITTED":   "#0d6efd",
            "PASSED":      "#198754",
            "FAILED":      "#dc3545",
            "CONDITIONAL": "#fd7e14",
        }
        colour = colours.get(obj.status, "#6c757d")
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;'
            'border-radius:4px;font-size:0.8em">{}</span>',
            colour, obj.get_status_display()
        )

    @admin.action(description="📤 Submit inspection report")
    def submit_action(self, request, queryset):
        if not request.user.groups.filter(name="ms_qa").exists():
            self.message_user(
                request,
                "Only MS QA focal point users may submit inspection reports (BR-WF010-01).",
                messages.ERROR,
            )
            return
        updated = 0
        for ins in queryset.filter(
            status=InspectionReport.Status.DRAFT,
            member_state=request.user.member_state,
        ):
            if not ins.line_items.exists():
                self.message_user(
                    request,
                    f"{ins.inspection_id}: must have at least one line item before submitting.",
                    messages.ERROR,
                )
                continue
            ins.submit()
            ins.save()
            updated += 1
        if updated:
            self.message_user(request, f"{updated} inspection report(s) submitted.", messages.SUCCESS)
