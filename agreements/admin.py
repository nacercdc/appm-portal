"""
agreements/admin.py
-------------------
M02 — Agreement / MoU & T&Cs Management

APPMAdminSite:
  AgreementVersion     — full lifecycle management (APPM-R06 / APPM-R01)
  MSAgreementAcceptance — read-only audit view

MSPortalSite:
  AgreementVersion     — read-only view + Accept action (MS-R06 only, BR-WF002-01)
  MSAgreementAcceptance — MS sees own acceptance history
"""
from django.contrib import admin, messages
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from appm.admin_sites import appm_admin, ms_portal
from notifications.audit import log_event
from .models import AgreementVersion, MSAgreementAcceptance


# ── APPM Back-Office ────────────────────────────────────────────

@admin.register(AgreementVersion, site=appm_admin)
class AgreementVersionAPPMAdmin(admin.ModelAdmin):
    list_display  = ("version_id", "member_state", "title", "status", "is_current",
                     "effective_date", "published_at", "published_by")
    list_filter   = ("status", "is_current", "member_state")
    search_fields = ("version_id", "title", "member_state__name")
    readonly_fields = ("version_id", "published_at", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("version_id", "member_state", "title", "document",
                           "summary_notes", "effective_date")}),
        (_("Status"), {"fields": ("status", "is_current")}),
        (_("Workflow"), {"fields": ("created_by", "approved_by", "published_by", "published_at")}),
        (_("Timestamps"), {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )
    actions = ["submit_for_approval_action", "publish_action"]

    def submit_for_approval_action(self, request, queryset):
        for obj in queryset.filter(status=AgreementVersion.Status.DRAFT):
            obj.submit_for_approval()
            obj.save()
            log_event(request, "AGREEMENT_SUBMITTED", "AgreementVersion",
                      obj.pk, obj.version_id, None, obj.status)
        self.message_user(request, "Selected drafts submitted for approval.")
    submit_for_approval_action.short_description = "Submit selected drafts for approval"

    def publish_action(self, request, queryset):
        for obj in queryset.filter(status=AgreementVersion.Status.PENDING_APPROVAL):
            obj.publish(published_by=request.user)
            obj.save()
            log_event(request, "AGREEMENT_PUBLISHED", "AgreementVersion",
                      obj.pk, obj.version_id, None, obj.status)
        self.message_user(request, "Selected versions published. All active MS set to Pending Acceptance.")
    publish_action.short_description = "Approve and publish selected versions"


@admin.register(MSAgreementAcceptance, site=appm_admin)
class MSAgreementAcceptanceAPPMAdmin(admin.ModelAdmin):
    list_display  = ("member_state", "agreement_version", "accepted_by",
                     "accepted_at", "accepted_ip", "document_viewed")
    list_filter   = ("agreement_version", "document_viewed")
    search_fields = ("member_state__ms_id", "member_state__name", "accepted_by__username")
    readonly_fields = [f.name for f in MSAgreementAcceptance._meta.fields]
    ordering = ("-accepted_at",)

    def has_view_permission(self, request, obj=None):  return True
    def has_add_permission(self, request):             return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False


# ── MS Portal ──────────────────────────────────────────────────

class MSAgreementIsolationMixin:
    """Restrict queryset to the requesting user's MS."""
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        if request.user.member_state:
            return qs.filter(member_state=request.user.member_state)
        return qs.none()


@admin.register(AgreementVersion, site=ms_portal)
class AgreementVersionMSAdmin(admin.ModelAdmin):
    """
    MS users can view current and historical agreement versions.
    MS-R06 can accept via the Accept action (BR-WF002-01).
    """
    list_display  = ("version_id", "title", "status", "is_current",
                     "effective_date", "acceptance_status_for_ms")
    list_filter   = ("status", "is_current")
    readonly_fields = [f.name for f in AgreementVersion._meta.fields]
    actions = ["accept_agreement"]

    def get_queryset(self, request):
        qs = super().get_queryset(request).filter(
            status__in=[AgreementVersion.Status.PUBLISHED, AgreementVersion.Status.SUPERSEDED]
        )
        # Scope to the requesting user's member_state
        if not request.user.is_superuser and request.user.member_state_id:
            qs = qs.filter(member_state=request.user.member_state)
        return qs

    def acceptance_status_for_ms(self, obj):
        """Shows whether the requesting MS has accepted this version."""
        # Used in change_list context — can't access request here easily; shown in list
        return "—"
    acceptance_status_for_ms.short_description = "Your Acceptance"

    def accept_agreement(self, request, queryset):
        """
        BR-WF002-01: Only MS-R06 may accept.
        BR-WF002-05: document_viewed must be confirmed (set to True in this action).
        """
        user = request.user

        # Check role
        if not (user.member_state and user.role_group == "MS-R06"):
            self.message_user(
                request,
                "Only the Senior Authorising Officer (MS-R06) may accept the agreement.",
                level=messages.ERROR,
            )
            return

        current = queryset.filter(is_current=True).first()
        if not current:
            self.message_user(request, "No current published agreement selected.", level=messages.WARNING)
            return

        # Check not already accepted
        if MSAgreementAcceptance.objects.filter(
            member_state=user.member_state, agreement_version=current
        ).exists():
            self.message_user(request, "Your organisation has already accepted this version.", level=messages.INFO)
            return

        ip = (request.META.get("HTTP_X_FORWARDED_FOR") or request.META.get("REMOTE_ADDR", ""))
        ip = ip.split(",")[0].strip() or None

        acceptance = MSAgreementAcceptance(
            member_state=user.member_state,
            agreement_version=current,
            accepted_by=user,
            accepted_at=timezone.now(),
            accepted_ip=ip,
            document_viewed=True,  # BR-WF002-05: confirmed by action
        )
        acceptance.save()  # triggers MemberState.agreement_status = ACCEPTED

        log_event(
            request, "AGREEMENT_ACCEPTED", "MSAgreementAcceptance",
            acceptance.pk,
            f"{user.member_state.ms_id}/{current.version_id}",
            None, "ACCEPTED",
        )
        self.message_user(
            request,
            f"Agreement {current.version_id} accepted on behalf of {user.member_state.name}. "
            "Inquiry submission is now available.",
        )
    accept_agreement.short_description = "Accept current agreement on behalf of my Member State"

    def has_view_permission(self, request, obj=None):  return True
    def has_add_permission(self, request):             return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False


@admin.register(MSAgreementAcceptance, site=ms_portal)
class MSAgreementAcceptanceMSAdmin(MSAgreementIsolationMixin, admin.ModelAdmin):
    """MS users see their own acceptance history (read-only)."""
    list_display   = ("agreement_version", "accepted_by", "accepted_at", "accepted_ip")
    readonly_fields = [f.name for f in MSAgreementAcceptance._meta.fields]
    ordering = ("-accepted_at",)

    def has_view_permission(self, request, obj=None):  return True
    def has_add_permission(self, request):             return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
