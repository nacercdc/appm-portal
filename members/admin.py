"""
members/admin.py
----------------
M14 — User & Access Administration + existing MemberState admin.

APPM back-office (/admin/):
  MemberStateAPPMAdmin — full CRUD for member states
  UserAPPMAdmin        — full user lifecycle: create, assign role, invite, deactivate
  UserInviteAdmin      — manage invite tokens (create, revoke, resend)

MS portal (/portal/):
  MemberStateMSAdmin   — MS-R07 may update own contact info only
  UserMSAdmin          — MS-R07 views own MS users (no add/delete)
"""
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from appm.admin_sites import appm_admin, ms_portal
from .models import DeliveryAddress, MemberState, User, UserInvite


# ── Shared inlines ──────────────────────────────────────────────

class DeliveryAddressInline(admin.TabularInline):
    model = DeliveryAddress
    extra = 1
    fields = ("label", "street", "city", "country", "postal_code",
              "contact_name", "contact_phone", "is_default")


class UserInviteInline(admin.TabularInline):
    model = UserInvite
    fk_name = "user"
    extra = 0
    fields = ("email", "role_group", "status", "expires_at", "accepted_at")
    readonly_fields = ("token", "status", "expires_at", "accepted_at", "created_at")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


# ── MemberState — APPM back-office ─────────────────────────────

@admin.register(MemberState, site=appm_admin)
class MemberStateAPPMAdmin(admin.ModelAdmin):
    list_display  = ("ms_id", "name", "country", "region", "status",
                     "base_currency", "updated_at")
    list_filter   = ("status", "region")
    search_fields = ("ms_id", "name", "country")
    readonly_fields = ("ms_id", "created_at", "updated_at")
    inlines       = [DeliveryAddressInline]
    fieldsets = (
        (None, {"fields": ("ms_id", "name", "country", "region",
                           "status", "base_currency")}),
        (_("Primary Contact"), {"fields": (
            "primary_contact_name", "primary_contact_email",
            "primary_contact_phone",
        )}),
        (_("Timestamps"), {"fields": ("created_at", "updated_at"),
                           "classes": ("collapse",)}),
    )


# ── MemberState — MS portal (MS-R07: own MS only) ──────────────

class MSIsolationMixin:
    """Filter queryset to request.user.member_state."""
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        if request.user.member_state:
            return qs.filter(pk=request.user.member_state.pk)
        return qs.none()


@admin.register(MemberState, site=ms_portal)
class MemberStateMSAdmin(MSIsolationMixin, admin.ModelAdmin):
    list_display  = ("ms_id", "name", "country", "status", "primary_contact_email")
    readonly_fields = ("ms_id", "name", "country", "region", "status",
                       "created_at", "updated_at")
    fields = ("ms_id", "name", "country", "region", "status",
              "primary_contact_name", "primary_contact_email",
              "primary_contact_phone", "created_at", "updated_at")
    inlines = [DeliveryAddressInline]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ── User — APPM back-office ─────────────────────────────────────

@admin.register(User, site=appm_admin)
class UserAPPMAdmin(BaseUserAdmin):
    list_display  = ("username", "get_full_name", "email", "member_state",
                     "is_appm_staff", "is_active", "role_group_display")
    list_filter   = ("is_appm_staff", "is_active", "groups", "member_state")
    search_fields = ("username", "first_name", "last_name", "email")
    actions       = ["send_invite_action", "activate_action", "deactivate_action"]
    inlines       = [UserInviteInline]

    fieldsets = BaseUserAdmin.fieldsets + (
        (_("APPM Profile"), {
            "fields": ("member_state", "is_appm_staff", "preferred_language",
                       "phone", "must_change_password", "created_by"),
        }),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        (_("APPM Profile"), {
            "fields": ("member_state", "is_appm_staff", "preferred_language",
                       "phone"),
        }),
    )

    @admin.display(description="Role")
    def role_group_display(self, obj):
        return obj.role_group or "—"

    # ── Admin actions ────────────────────────────────────────────

    @admin.action(description="📧 Send login invite email (ADL-027)")
    def send_invite_action(self, request, queryset):
        """Create a UserInvite for each selected active user and log the event."""
        created = 0
        for user in queryset.filter(is_active=True):
            # Revoke any existing pending invites
            user.invites.filter(status=UserInvite.Status.PENDING).update(
                status=UserInvite.Status.REVOKED
            )
            invite = UserInvite.objects.create(
                user=user,
                email=user.email,
                created_by=request.user,
            )
            created += 1
            # Audit
            try:
                from notifications.audit import log_event
                log_event(
                    request, "INVITE", "User", user.pk, user.username,
                    notes=f"Invite token {invite.token[:8]}… created.",
                )
            except Exception:
                pass
        self.message_user(
            request,
            f"{created} invite(s) created. Token(s) visible in User → Invites inline.",
            messages.SUCCESS,
        )

    @admin.action(description="✅ Activate selected users")
    def activate_action(self, request, queryset):
        updated = queryset.filter(is_active=False).update(is_active=True)
        self.message_user(request, f"{updated} user(s) activated.", messages.SUCCESS)

    @admin.action(description="🚫 Deactivate selected users")
    def deactivate_action(self, request, queryset):
        # Prevent self-deactivation
        updated = queryset.exclude(pk=request.user.pk).filter(
            is_active=True
        ).update(is_active=False)
        self.message_user(request, f"{updated} user(s) deactivated.", messages.WARNING)


# ── UserInvite — APPM back-office ──────────────────────────────

@admin.register(UserInvite, site=appm_admin)
class UserInviteAdmin(admin.ModelAdmin):
    list_display  = ("email", "user", "role_group", "status", "expires_at",
                     "is_valid_display", "created_by", "created_at")
    list_filter   = ("status",)
    search_fields = ("email", "user__username")
    readonly_fields = ("token", "status", "expires_at", "accepted_at", "created_at")
    actions       = ["revoke_action", "resend_action"]

    @admin.display(description="Valid?", boolean=True)
    def is_valid_display(self, obj):
        return obj.is_valid

    @admin.action(description="🚫 Revoke selected invites")
    def revoke_action(self, request, queryset):
        updated = queryset.filter(status=UserInvite.Status.PENDING).update(
            status=UserInvite.Status.REVOKED
        )
        self.message_user(request, f"{updated} invite(s) revoked.", messages.WARNING)

    @admin.action(description="🔁 Revoke and re-create invites")
    def resend_action(self, request, queryset):
        created = 0
        for invite in queryset.filter(status=UserInvite.Status.PENDING):
            invite.status = UserInvite.Status.REVOKED
            invite.save(update_fields=["status"])
            UserInvite.objects.create(
                user=invite.user,
                email=invite.email,
                role_group=invite.role_group,
                created_by=request.user,
            )
            created += 1
        self.message_user(request, f"{created} invite(s) re-created.", messages.SUCCESS)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


# ── User — MS portal ────────────────────────────────────────────

@admin.register(User, site=ms_portal)
class UserMSAdmin(admin.ModelAdmin):
    list_display  = ("username", "get_full_name", "email", "is_active",
                     "role_group_display")
    search_fields = ("username", "first_name", "last_name", "email")
    readonly_fields = ("username", "email", "member_state", "is_appm_staff",
                       "date_joined")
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
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Role")
    def role_group_display(self, obj):
        return obj.role_group or "—"
