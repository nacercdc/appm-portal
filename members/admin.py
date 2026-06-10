"""
members/admin.py
----------------
Registers MemberState, DeliveryAddress, User on both admin sites.
APPMAdminSite: full CRUD for APPM-R01 / APPM-R06
MSPortalSite:  read-only + limited update for MS-R07 (own MS only)
"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _
from appm.admin_sites import appm_admin, ms_portal
from .models import MemberState, DeliveryAddress, User


# ── Shared inlines ──────────────────────────────────────────────
class DeliveryAddressInline(admin.TabularInline):
    model = DeliveryAddress
    extra = 1
    fields = ("label", "street", "city", "country", "postal_code",
              "contact_name", "contact_phone", "is_default")


# ── MemberState — APPM back-office ─────────────────────────────
#@appm_admin.register(MemberState)
@admin.register(MemberState, site=appm_admin)
class MemberStateAPPMAdmin(admin.ModelAdmin):
    list_display  = ("ms_id", "name", "country", "region", "status", "base_currency", "updated_at")
    list_filter   = ("status", "region")
    search_fields = ("ms_id", "name", "country")
    readonly_fields = ("ms_id", "created_at", "updated_at")
    inlines       = [DeliveryAddressInline]
    fieldsets = (
        (None, {"fields": ("ms_id", "name", "country", "region", "status", "base_currency")}),
        (_("Primary Contact"), {"fields": ("primary_contact_name", "primary_contact_email", "primary_contact_phone")}),
        (_("Timestamps"), {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )


# ── MemberState — MS portal (MS-R07: own MS only) ───────────────
class MSIsolationMixin:
    """Filter queryset to request.user.member_state.  Apply to every portal ModelAdmin."""
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        if request.user.member_state:
            return qs.filter(pk=request.user.member_state.pk)
        return qs.none()


#@ms_portal.register(MemberState)
@admin.register(MemberState, site=ms_portal)
class MemberStateMSAdmin(MSIsolationMixin, admin.ModelAdmin):
    list_display = ("ms_id", "name", "country", "status", "primary_contact_email")
    readonly_fields = ("ms_id", "name", "country", "region", "status", "created_at", "updated_at")
    # MS-R07 may update contact info only
    fields = ("ms_id", "name", "country", "region", "status",
              "primary_contact_name", "primary_contact_email", "primary_contact_phone",
              "created_at", "updated_at")
    inlines = [DeliveryAddressInline]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ── User — APPM back-office ─────────────────────────────────────
#@appm_admin.register(User)
@admin.register(User, site=appm_admin)
class UserAPPMAdmin(BaseUserAdmin):
    list_display  = ("username", "get_full_name", "email", "member_state",
                     "is_appm_staff", "is_active", "role_group")
    list_filter   = ("is_appm_staff", "is_active", "member_state")
    search_fields = ("username", "first_name", "last_name", "email")
    fieldsets = BaseUserAdmin.fieldsets + (
        (_("APPM Profile"), {
            "fields": ("member_state", "is_appm_staff", "preferred_language",
                       "phone", "must_change_password", "created_by")
        }),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        (_("APPM Profile"), {
            "fields": ("member_state", "is_appm_staff", "preferred_language", "phone")
        }),
    )

    def role_group(self, obj):
        return obj.role_group or "—"
    role_group.short_description = "Role"

    def send_invite(self, request, queryset):
        """Send set-password invite email to selected users (ADL-027)."""
        from django.contrib.auth.forms import PasswordResetForm
        for user in queryset.filter(is_active=True):
            form = PasswordResetForm({"email": user.email})
            if form.is_valid():
                form.save(request=request, use_https=request.is_secure(),
                          email_template_name="registration/invite_email.html",
                          subject_template_name="registration/invite_subject.txt")
        self.message_user(request, f"Invite sent to {queryset.count()} user(s).")
    send_invite.short_description = "Send login invite email"
    actions = ["send_invite"]


# ── User — MS portal (MS-R07: own MS users only) ────────────────
#@ms_portal.register(User)
@admin.register(User, site=ms_portal)
class UserMSAdmin(admin.ModelAdmin):
    list_display  = ("username", "get_full_name", "email", "is_active", "role_group")
    search_fields = ("username", "first_name", "last_name", "email")
    readonly_fields = ("username", "email", "member_state", "is_appm_staff", "date_joined")
    fields = ("username", "first_name", "last_name", "email", "is_active",
              "preferred_language", "phone", "groups", "member_state",
              "is_appm_staff", "date_joined")

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        if request.user.member_state:
            return qs.filter(member_state=request.user.member_state)
        return qs.none()

    def has_add_permission(self, request):
        # MS-R07 cannot create users — APPM-R06 creates, then MS-R07 manages
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def role_group(self, obj):
        return obj.role_group or "—"
    role_group.short_description = "Role"
