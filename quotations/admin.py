"""
quotations/admin.py
-------------------
M06 — Quotation Management admin registrations.

APPM back-office (/admin/):
  QuotationAdmin          — prepare and issue quotations
  QuotationLineItemAdmin  — read-only audit view

MS portal (/portal/):
  QuotationMSAdmin        — MS authoriser views and accepts/declines issued quotations
"""
from django.contrib import admin, messages
from django.utils.html import format_html
from appm.admin_sites import appm_admin, ms_portal
from .models import Quotation, QuotationLineItem


# ── Shared inline ────────────────────────────────────────────────

class QuotationLineItemInline(admin.TabularInline):
    model = QuotationLineItem
    extra = 1
    fields = ["product", "quantity", "unit_of_measure", "unit_price",
              "total_price", "lead_time_days", "notes"]
    readonly_fields = ["total_price"]


class QuotationLineItemReadOnlyInline(admin.TabularInline):
    model = QuotationLineItem
    extra = 0
    fields = ["line_number", "product", "quantity", "unit_of_measure",
              "unit_price", "total_price", "lead_time_days"]
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


# ── APPM back-office ─────────────────────────────────────────────

@admin.register(Quotation, site=appm_admin)
class QuotationAdmin(admin.ModelAdmin):
    list_display  = ["quotation_id", "inquiry", "ms_name", "version",
                     "status", "total_amount", "currency", "valid_until", "issued_at"]
    list_filter   = ["status", "currency"]
    search_fields = ["quotation_id", "inquiry__inquiry_id",
                     "inquiry__member_state__name"]
    readonly_fields = ["quotation_id", "status", "issued_at", "responded_at",
                       "responded_by", "total_amount", "created_at", "updated_at"]
    fieldsets = [
        ("Reference", {"fields": ["quotation_id", "status", "version"]}),
        ("Inquiry Link", {"fields": ["inquiry"]}),
        ("Commercial Terms", {"fields": [
            "currency", "incoterms", "valid_until", "total_amount", "notes"
        ]}),
        ("Authorship", {"fields": ["prepared_by", "issued_by", "issued_at"]}),
        ("MS Response", {"fields": ["responded_by", "responded_at", "decline_reason"],
                         "classes": ["collapse"]}),
        ("Audit", {"fields": ["created_at", "updated_at"], "classes": ["collapse"]}),
    ]
    inlines = [QuotationLineItemInline]
    actions = ["issue_action"]

    @admin.display(description="Member State")
    def ms_name(self, obj):
        return obj.inquiry.member_state.name if obj.inquiry else "—"

    @admin.action(description="📨 Issue quotation to MS (DRAFT → ISSUED)")
    def issue_action(self, request, queryset):
        updated = 0
        for quo in queryset.filter(status=Quotation.Status.DRAFT):
            if not quo.line_items.exists():
                self.message_user(
                    request,
                    f"{quo.quotation_id}: must have at least one line item.",
                    messages.ERROR
                )
                continue
            quo.issue(issued_by=request.user)
            quo.save()
            updated += 1
        self.message_user(request, f"{updated} quotation(s) issued.", messages.SUCCESS)


@admin.register(QuotationLineItem, site=appm_admin)
class QuotationLineItemAdmin(admin.ModelAdmin):
    list_display  = ["quotation", "line_number", "product", "quantity",
                     "unit_price", "total_price"]
    list_filter   = ["quotation__status"]
    search_fields = ["quotation__quotation_id", "product__name"]
    readonly_fields = ["total_price", "line_number"]

    def has_delete_permission(self, request, obj=None):
        # Cannot delete lines from issued/accepted quotations
        if obj and obj.quotation.status not in [Quotation.Status.DRAFT]:
            return False
        return True


# ── MS portal ────────────────────────────────────────────────────

@admin.register(Quotation, site=ms_portal)
class QuotationMSAdmin(admin.ModelAdmin):
    list_display  = ["quotation_id", "inquiry_ref", "version", "status_badge",
                     "total_amount", "currency", "valid_until", "issued_at"]
    list_filter   = ["status"]
    search_fields = ["quotation_id", "inquiry__inquiry_id"]
    readonly_fields = ["quotation_id", "inquiry", "version", "status",
                       "prepared_by", "issued_by", "issued_at", "valid_until",
                       "currency", "incoterms", "total_amount", "notes",
                       "responded_by", "responded_at", "decline_reason",
                       "created_at", "updated_at"]
    inlines = [QuotationLineItemReadOnlyInline]
    actions = ["accept_action", "decline_action"]

    def has_view_permission(self, request, obj=None):
        return True

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if hasattr(request.user, "member_state") and request.user.member_state:
            return qs.filter(
                inquiry__member_state=request.user.member_state,
                status__in=[
                    Quotation.Status.ISSUED,
                    Quotation.Status.ACCEPTED,
                    Quotation.Status.DECLINED,
                    Quotation.Status.EXPIRED,
                ]
            )
        return qs.none()

    @admin.display(description="Inquiry")
    def inquiry_ref(self, obj):
        return obj.inquiry.inquiry_id if obj.inquiry else "—"

    @admin.display(description="Status")
    def status_badge(self, obj):
        colours = {
            "DRAFT":      "#6c757d",
            "ISSUED":     "#0d6efd",
            "ACCEPTED":   "#198754",
            "DECLINED":   "#dc3545",
            "EXPIRED":    "#6c757d",
            "SUPERSEDED": "#6c757d",
        }
        colour = colours.get(obj.status, "#6c757d")
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;'
            'border-radius:4px;font-size:0.8em">{}</span>',
            colour, obj.get_status_display()
        )

    def _check_authoriser_role(self, request):
        """BR-WF006-05: only ms_authoriser group may respond to quotations."""
        return request.user.groups.filter(name="ms_authoriser").exists()

    @admin.action(description="✅ Accept quotation")
    def accept_action(self, request, queryset):
        if not self._check_authoriser_role(request):
            self.message_user(
                request,
                "Only the MS Authoriser (MS-R06) may accept quotations (BR-WF006-05).",
                messages.ERROR
            )
            return
        updated = 0
        for quo in queryset.filter(
            status=Quotation.Status.ISSUED,
            inquiry__member_state=request.user.member_state
        ):
            quo.accept(responded_by=request.user)
            quo.save()
            updated += 1
        self.message_user(request, f"{updated} quotation(s) accepted.", messages.SUCCESS)

    @admin.action(description="❌ Decline quotation")
    def decline_action(self, request, queryset):
        if not self._check_authoriser_role(request):
            self.message_user(
                request,
                "Only the MS Authoriser (MS-R06) may decline quotations (BR-WF006-05).",
                messages.ERROR
            )
            return
        updated = 0
        for quo in queryset.filter(
            status=Quotation.Status.ISSUED,
            inquiry__member_state=request.user.member_state
        ):
            quo.decline(
                reason="Declined via portal — MS to provide written rationale.",
                responded_by=request.user
            )
            quo.save()
            updated += 1
        self.message_user(request, f"{updated} quotation(s) declined.", messages.WARNING)
