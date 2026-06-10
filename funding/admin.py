"""
funding/admin.py
----------------
M04 — Funding Visibility admin registrations.

APPM back-office (/admin/):
  FXRateAdmin           — APPM finance enters/views FX rates
  FundingSourceAdmin    — APPM finance manages funding sources
  FundingAllocationAdmin — APPM finance allocates funding to orders

MS portal (/portal/):
  FundingAllocationMSAdmin — MS read-only view of own funding lines
"""
from django.contrib import admin, messages
from django.db.models import Sum
from django.utils.html import format_html

from appm.admin_sites import appm_admin, ms_portal
from .models import FXRate, FundingAllocation, FundingSource


# ── Inline ────────────────────────────────────────────────────────

class FundingAllocationInline(admin.TabularInline):
    model = FundingAllocation
    extra = 1
    fields = ["order", "committed_amount", "currency", "allocation_date", "notes"]
    readonly_fields = ["created_at"]


# ── APPM back-office ─────────────────────────────────────────────

@admin.register(FXRate, site=appm_admin)
class FXRateAdmin(admin.ModelAdmin):
    list_display  = ["from_currency", "to_currency", "rate", "effective_date", "entered_by"]
    list_filter   = ["from_currency", "to_currency"]
    search_fields = ["from_currency", "to_currency"]
    readonly_fields = ["created_at"]
    ordering      = ["-effective_date"]

    def save_model(self, request, obj, form, change):
        if not change:
            obj.entered_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(FundingSource, site=appm_admin)
class FundingSourceAdmin(admin.ModelAdmin):
    list_display  = ["fund_id", "name", "donor", "fund_type", "currency",
                     "total_amount", "committed_display", "available_display", "status"]
    list_filter   = ["fund_type", "status", "currency"]
    search_fields = ["fund_id", "name", "donor"]
    readonly_fields = ["fund_id", "committed_display", "available_display",
                       "created_at", "updated_at"]
    fieldsets = [
        ("Reference", {"fields": ["fund_id", "name", "donor", "fund_type", "status"]}),
        ("Financials", {"fields": ["currency", "total_amount",
                                   "committed_display", "available_display"]}),
        ("Period",  {"fields": ["start_date", "end_date"]}),
        ("Notes",   {"fields": ["notes", "created_by"]}),
        ("Audit",   {"fields": ["created_at", "updated_at"], "classes": ["collapse"]}),
    ]
    inlines = [FundingAllocationInline]

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    @admin.display(description="Committed")
    def committed_display(self, obj):
        return f"{obj.currency} {obj.committed_amount:,.2f}"

    @admin.display(description="Available")
    def available_display(self, obj):
        bal = obj.available_balance
        colour = "#198754" if bal > 0 else "#dc3545"
        return format_html(
            '<span style="color:{};font-weight:bold">{} {:,.2f}</span>',
            colour, obj.currency, bal,
        )


@admin.register(FundingAllocation, site=appm_admin)
class FundingAllocationAdmin(admin.ModelAdmin):
    list_display  = ["funding_source", "order", "currency", "committed_amount",
                     "allocation_date", "allocated_by"]
    list_filter   = ["currency", "funding_source__fund_type"]
    search_fields = ["funding_source__fund_id", "order__order_id"]
    readonly_fields = ["created_at"]

    def save_model(self, request, obj, form, change):
        if not change:
            obj.allocated_by = request.user
        super().save_model(request, obj, form, change)


# ── MS portal ────────────────────────────────────────────────────

@admin.register(FundingAllocation, site=ms_portal)
class FundingAllocationMSAdmin(admin.ModelAdmin):
    list_display  = ["funding_source", "order", "currency", "committed_amount",
                     "allocation_date"]
    list_filter   = ["currency"]
    search_fields = ["funding_source__fund_id", "order__order_id"]
    readonly_fields = [f.name for f in FundingAllocation._meta.get_fields()
                       if hasattr(f, "name") and f.name not in ("id",)]

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if hasattr(request.user, "member_state") and request.user.member_state:
            return qs.filter(order__member_state=request.user.member_state)
        return qs.none()

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
