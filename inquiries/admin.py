"""
inquiries/admin.py
------------------
M05 — Inquiry Management admin registrations.

APPM back-office (/admin/):
  InquiryAdmin          — full lifecycle; take_for_review / accept / reject actions
  InquiryLineItemAdmin  — read-only audit view

MS portal (/portal/):
  InquiryMSAdmin        — MS can create/edit DRAFT, submit, cancel own inquiries
"""
from django.contrib import admin, messages
from django.utils.html import format_html
from appm.admin_sites import appm_admin, ms_portal
from .models import Inquiry, InquiryLineItem


# ── Shared inline ────────────────────────────────────────────────

class InquiryLineItemInline(admin.TabularInline):
    model = InquiryLineItem
    extra = 1
    fields = ["product", "quantity_requested", "unit_of_measure", "notes"]


class InquiryLineItemReadOnlyInline(admin.TabularInline):
    model = InquiryLineItem
    extra = 0
    fields = ["line_number", "product", "quantity_requested", "unit_of_measure", "notes"]
    readonly_fields = ["line_number", "product", "quantity_requested", "unit_of_measure", "notes"]
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


# ── APPM back-office ─────────────────────────────────────────────

@admin.register(Inquiry, site=appm_admin)
class InquiryAdmin(admin.ModelAdmin):
    list_display  = ["inquiry_id", "member_state", "title", "status",
                     "submitted_at", "reviewed_by"]
    list_filter   = ["status", "member_state"]
    search_fields = ["inquiry_id", "title", "member_state__name"]
    readonly_fields = ["inquiry_id", "status", "submitted_at", "reviewed_at",
                       "reviewed_by", "created_at", "updated_at"]
    fieldsets = [
        ("Reference", {"fields": ["inquiry_id", "status"]}),
        ("Inquiry Details", {"fields": [
            "member_state", "submitted_by", "title", "description",
            "expected_delivery_date", "delivery_address"
        ]}),
        ("Review", {"fields": [
            "reviewed_by", "reviewed_at", "review_notes", "rejection_reason"
        ]}),
        ("Audit", {"fields": ["submitted_at", "created_at", "updated_at"],
                   "classes": ["collapse"]}),
    ]
    inlines = [InquiryLineItemReadOnlyInline]
    actions = ["take_for_review_action", "accept_action", "reject_action"]

    @admin.action(description="📥 Take for review (SUBMITTED → UNDER_REVIEW)")
    def take_for_review_action(self, request, queryset):
        updated = 0
        for inq in queryset.filter(status=Inquiry.Status.SUBMITTED):
            inq.take_for_review(reviewed_by=request.user)
            inq.save()
            updated += 1
        self.message_user(request, f"{updated} inquiry/inquiries taken for review.",
                          messages.SUCCESS)

    @admin.action(description="✅ Accept inquiry (UNDER_REVIEW → ACCEPTED)")
    def accept_action(self, request, queryset):
        updated = 0
        for inq in queryset.filter(status=Inquiry.Status.UNDER_REVIEW):
            inq.accept()
            inq.save()
            updated += 1
        self.message_user(request, f"{updated} inquiry/inquiries accepted.",
                          messages.SUCCESS)

    @admin.action(description="❌ Reject inquiry (UNDER_REVIEW → REJECTED)")
    def reject_action(self, request, queryset):
        updated = 0
        for inq in queryset.filter(status=Inquiry.Status.UNDER_REVIEW):
            inq.reject(reason="Rejected via bulk action — please update rejection reason.")
            inq.save()
            updated += 1
        self.message_user(request, f"{updated} inquiry/inquiries rejected.",
                          messages.WARNING)


@admin.register(InquiryLineItem, site=appm_admin)
class InquiryLineItemAdmin(admin.ModelAdmin):
    list_display  = ["inquiry", "line_number", "product", "quantity_requested", "unit_of_measure"]
    list_filter   = ["inquiry__status"]
    search_fields = ["inquiry__inquiry_id", "product__name"]
    readonly_fields = [f.name for f in InquiryLineItem._meta.get_fields()
                       if hasattr(f, 'name')]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


# ── MS portal ────────────────────────────────────────────────────

class InquiryLineItemMSInline(admin.TabularInline):
    model = InquiryLineItem
    extra = 1
    fields = ["product", "quantity_requested", "unit_of_measure", "notes"]

    def has_change_permission(self, request, obj=None):
        # Lock lines once inquiry is submitted
        if obj and obj.status != Inquiry.Status.DRAFT:
            return False
        return True

    def has_delete_permission(self, request, obj=None):
        if obj and obj.status != Inquiry.Status.DRAFT:
            return False
        return True


@admin.register(Inquiry, site=ms_portal)
class InquiryMSAdmin(admin.ModelAdmin):
    list_display  = ["inquiry_id", "title", "status", "submitted_at", "status_badge"]
    list_filter   = ["status"]
    search_fields = ["inquiry_id", "title"]
    readonly_fields = ["inquiry_id", "status", "submitted_at", "reviewed_by",
                       "reviewed_at", "rejection_reason", "created_at", "updated_at"]
    fieldsets = [
        ("Reference", {"fields": ["inquiry_id", "status"]}),
        ("Inquiry Details", {"fields": [
            "title", "description", "expected_delivery_date", "delivery_address"
        ]}),
        ("Review Outcome", {"fields": ["reviewed_at", "rejection_reason"],
                            "classes": ["collapse"]}),
    ]
    inlines = [InquiryLineItemMSInline]
    actions = ["submit_action", "cancel_action"]

    def has_view_permission(self, request, obj=None):
        return True

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if hasattr(request.user, "member_state") and request.user.member_state:
            return qs.filter(member_state=request.user.member_state)
        return qs.none()

    def save_model(self, request, obj, form, change):
        if not change:
            obj.member_state = request.user.member_state
            obj.submitted_by = request.user
        super().save_model(request, obj, form, change)

    def has_change_permission(self, request, obj=None):
        if obj and obj.status != Inquiry.Status.DRAFT:
            return False
        return True

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Status")
    def status_badge(self, obj):
        colours = {
            "DRAFT":        "#6c757d",
            "SUBMITTED":    "#0d6efd",
            "UNDER_REVIEW": "#fd7e14",
            "ACCEPTED":     "#198754",
            "REJECTED":     "#dc3545",
            "CANCELLED":    "#6c757d",
        }
        colour = colours.get(obj.status, "#6c757d")
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;'
            'border-radius:4px;font-size:0.8em">{}</span>',
            colour, obj.get_status_display()
        )

    @admin.action(description="📤 Submit inquiry for APPM review")
    def submit_action(self, request, queryset):
        # Agreement gate (BR-WF005-03)
        ms = request.user.member_state
        if ms and not ms.has_accepted_agreement():
            self.message_user(
                request,
                "Your Member State must accept the current agreement before submitting inquiries.",
                messages.ERROR
            )
            return
        updated = 0
        for inq in queryset.filter(
            status=Inquiry.Status.DRAFT,
            member_state=request.user.member_state
        ):
            if not inq.line_items.exists():
                self.message_user(
                    request,
                    f"{inq.inquiry_id}: must have at least one line item (BR-WF005-02).",
                    messages.ERROR
                )
                continue
            inq.submit()
            inq.save()
            updated += 1
        if updated:
            self.message_user(request, f"{updated} inquiry/inquiries submitted.",
                              messages.SUCCESS)

    @admin.action(description="🚫 Cancel inquiry")
    def cancel_action(self, request, queryset):
        updated = 0
        for inq in queryset.filter(
            status__in=[Inquiry.Status.DRAFT, Inquiry.Status.SUBMITTED],
            member_state=request.user.member_state
        ):
            inq.cancel()
            inq.save()
            updated += 1
        self.message_user(request, f"{updated} inquiry/inquiries cancelled.",
                          messages.SUCCESS)
