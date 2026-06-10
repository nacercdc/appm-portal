"""
planning/admin.py
-----------------
M15 — Procurement Planning Support

APPM back-office (/admin/):
  PlanningCycleAdmin      — full CRUD; open/close actions
  ProcurementPlanAPPMAdmin — review queue; approve/reject/activate/close actions
  ProcurementPlanItemInline

MS portal (/portal/):
  ProcurementPlanMSAdmin   — MS creates and submits own plans
  ProcurementPlanItemInline (editable only in DRAFT)
"""
from django.contrib import admin, messages
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from appm.admin_sites import appm_admin, ms_portal
from .models import PlanningCycle, ProcurementPlan, ProcurementPlanItem


# ── Shared inline ────────────────────────────────────────────────

class ProcurementPlanItemInline(admin.TabularInline):
    model  = ProcurementPlanItem
    extra  = 1
    fields = ("product", "estimated_quantity", "unit_of_measure",
              "estimated_budget", "priority", "expected_delivery_date",
              "is_converted_display", "notes")
    readonly_fields = ("line_number", "is_converted_display")

    @admin.display(description="Converted?", boolean=True)
    def is_converted_display(self, obj):
        return obj.is_converted if obj.pk else False

    def has_change_permission(self, request, obj=None):
        # Items are editable only while plan is DRAFT
        if obj and obj.status != ProcurementPlan.Status.DRAFT:
            return False
        return super().has_change_permission(request, obj)

    def has_add_permission(self, request, obj=None):
        if obj and obj.status != ProcurementPlan.Status.DRAFT:
            return False
        return super().has_add_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj and obj.status != ProcurementPlan.Status.DRAFT:
            return False
        return super().has_delete_permission(request, obj)


# ── Planning Cycle — APPM back-office ───────────────────────────

@admin.register(PlanningCycle, site=appm_admin)
class PlanningCycleAdmin(admin.ModelAdmin):
    list_display  = ("cycle_id", "name", "cycle_type", "year",
                     "start_date", "end_date", "submission_deadline", "status")
    list_filter   = ("status", "cycle_type", "year")
    search_fields = ("cycle_id", "name")
    readonly_fields = ("cycle_id", "created_at", "updated_at")
    actions       = ["close_cycles_action"]
    fieldsets = (
        (None, {"fields": ("cycle_id", "name", "cycle_type", "year",
                           "start_date", "end_date", "submission_deadline",
                           "status", "notes", "created_by")}),
        (_("Timestamps"), {"fields": ("created_at", "updated_at"),
                           "classes": ("collapse",)}),
    )

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    @admin.action(description="🔒 Close selected cycles")
    def close_cycles_action(self, request, queryset):
        updated = queryset.filter(status=PlanningCycle.Status.OPEN).update(
            status=PlanningCycle.Status.CLOSED
        )
        self.message_user(request, f"{updated} cycle(s) closed.", messages.WARNING)


# ── Procurement Plan — APPM back-office ─────────────────────────

@admin.register(ProcurementPlan, site=appm_admin)
class ProcurementPlanAPPMAdmin(admin.ModelAdmin):
    list_display  = ("plan_id", "member_state", "cycle", "title", "status",
                     "items_count_display", "total_budget", "submitted_at",
                     "approved_at", "reviewed_by")
    list_filter   = ("status", "cycle", "member_state")
    search_fields = ("plan_id", "title", "member_state__name")
    readonly_fields = ("plan_id", "status", "submitted_at", "approved_at",
                       "rejected_at", "created_at", "updated_at")
    actions       = ["approve_action", "reject_action", "activate_action",
                     "close_action", "cancel_action",
                     "convert_to_inquiry_action"]
    inlines       = [ProcurementPlanItemInline]
    fieldsets = (
        (None, {"fields": ("plan_id", "member_state", "cycle", "title",
                           "description", "total_budget", "currency",
                           "status", "notes")}),
        (_("Review"), {"fields": ("reviewed_by", "rejection_reason")}),
        (_("Timestamps"), {"fields": ("submitted_at", "approved_at",
                                       "rejected_at", "created_at", "updated_at"),
                           "classes": ("collapse",)}),
    )

    @admin.display(description="Items")
    def items_count_display(self, obj):
        return obj.items_count

    # ── Admin actions ─────────────────────────────────────────────

    @admin.action(description="✅ Approve selected plans")
    def approve_action(self, request, queryset):
        done = 0
        for plan in queryset.filter(status=ProcurementPlan.Status.SUBMITTED):
            plan.approve()
            plan.reviewed_by = request.user
            plan.save()
            done += 1
        self.message_user(request, f"{done} plan(s) approved.", messages.SUCCESS)

    @admin.action(description="❌ Reject selected plans")
    def reject_action(self, request, queryset):
        done = 0
        for plan in queryset.filter(status=ProcurementPlan.Status.SUBMITTED):
            plan.reject(reason="Rejected via admin action — please revise.")
            plan.reviewed_by = request.user
            plan.save()
            done += 1
        self.message_user(request, f"{done} plan(s) rejected.", messages.WARNING)

    @admin.action(description="▶️ Activate approved plans")
    def activate_action(self, request, queryset):
        done = 0
        for plan in queryset.filter(status=ProcurementPlan.Status.APPROVED):
            plan.activate()
            plan.save()
            done += 1
        self.message_user(request, f"{done} plan(s) activated.", messages.SUCCESS)

    @admin.action(description="🔒 Close active plans")
    def close_action(self, request, queryset):
        done = 0
        for plan in queryset.filter(status=ProcurementPlan.Status.ACTIVE):
            plan.close()
            plan.save()
            done += 1
        self.message_user(request, f"{done} plan(s) closed.", messages.WARNING)

    @admin.action(description="🚫 Cancel plans")
    def cancel_action(self, request, queryset):
        done = 0
        for plan in queryset.filter(
            status__in=[ProcurementPlan.Status.APPROVED,
                        ProcurementPlan.Status.ACTIVE]
        ):
            plan.cancel()
            plan.save()
            done += 1
        self.message_user(request, f"{done} plan(s) cancelled.", messages.WARNING)

    @admin.action(description="📋 Convert active plan items to Inquiry")
    def convert_to_inquiry_action(self, request, queryset):
        """
        For each ACTIVE plan, create one Inquiry + InquiryLineItems for
        all unconverted plan items.  Sets plan_item.inquiry_line_item for
        traceability.
        """
        from datetime import timedelta
        from inquiries.models import Inquiry, InquiryLineItem

        created = 0
        for plan in queryset.filter(status=ProcurementPlan.Status.ACTIVE):
            unconverted = plan.items.filter(inquiry_line_item__isnull=True)
            if not unconverted.exists():
                continue
            inq = Inquiry.objects.create(
                member_state=plan.member_state,
                submitted_by=request.user,
                title=f"Auto-generated from {plan.plan_id}",
                description=(
                    f"Inquiry generated from procurement plan {plan.plan_id} "
                    f"({plan.title})."
                ),
                expected_delivery_date=(
                    timezone.now().date() + timedelta(days=180)
                ),
            )
            for item in unconverted:
                ili = InquiryLineItem.objects.create(
                    inquiry=inq,
                    product=item.product,
                    quantity_requested=item.estimated_quantity,
                    unit_of_measure=item.unit_of_measure,
                    notes=item.notes,
                )
                item.inquiry_line_item = ili
                item.save(update_fields=["inquiry_line_item"])
            created += 1
        self.message_user(
            request,
            f"{created} inquiry(ies) created from plan(s).",
            messages.SUCCESS,
        )


# ── Procurement Plan — MS portal ─────────────────────────────────

@admin.register(ProcurementPlan, site=ms_portal)
class ProcurementPlanMSAdmin(admin.ModelAdmin):
    list_display  = ("plan_id", "cycle", "title", "status",
                     "items_count_display", "submitted_at")
    list_filter   = ("status", "cycle")
    search_fields = ("plan_id", "title")
    readonly_fields = ("plan_id", "status", "submitted_at", "approved_at",
                       "rejected_at", "rejection_reason",
                       "created_at", "updated_at")
    actions       = ["submit_action"]
    inlines       = [ProcurementPlanItemInline]
    fieldsets = (
        (None, {"fields": ("plan_id", "cycle", "title", "description",
                           "total_budget", "currency", "status",
                           "rejection_reason", "notes")}),
        (_("Timestamps"), {"fields": ("submitted_at", "approved_at",
                                       "rejected_at", "created_at", "updated_at"),
                           "classes": ("collapse",)}),
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        if request.user.member_state:
            return qs.filter(member_state=request.user.member_state)
        return qs.none()

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
            if request.user.member_state:
                obj.member_state = request.user.member_state
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        # MS can only delete DRAFT plans
        if obj and obj.status != ProcurementPlan.Status.DRAFT:
            return False
        return super().has_delete_permission(request, obj)

    @admin.display(description="Items")
    def items_count_display(self, obj):
        return obj.items_count

    @admin.action(description="📤 Submit selected plans for APPM review")
    def submit_action(self, request, queryset):
        done = 0
        for plan in queryset.filter(status=ProcurementPlan.Status.DRAFT):
            if not plan.items.exists():
                self.message_user(
                    request,
                    f"{plan.plan_id} has no items — cannot submit.",
                    messages.ERROR,
                )
                continue
            plan.submit()
            plan.save()
            done += 1
        self.message_user(
            request,
            f"{done} plan(s) submitted for review.",
            messages.SUCCESS,
        )
