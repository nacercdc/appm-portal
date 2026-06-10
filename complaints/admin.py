"""
complaints/admin.py
-------------------
M11 — Complaints & Case Management admin registrations.

APPM back-office (/admin/):
  ComplaintAdmin — full lifecycle; investigate / escalate / resolve / close actions

MS portal (/portal/):
  ComplaintMSAdmin — MS submits/views own complaints, adds case notes

Business rules enforced here:
  BR-WF011-03  Only appm_cs may investigate / resolve / close
  BR-WF011-05  RESOLVED complaint requires resolution_notes
"""
from django.contrib import admin, messages
from django.utils.html import format_html

from appm.admin_sites import appm_admin, ms_portal
from .models import Complaint, CaseNote


# ── Shared inline ─────────────────────────────────────────────────

class CaseNoteInline(admin.TabularInline):
    model = CaseNote
    extra = 1
    fields = ["note", "is_internal", "author"]
    readonly_fields = ["created_at"]

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class CaseNotePublicInline(admin.TabularInline):
    """MS portal: only non-internal notes visible."""
    model = CaseNote
    extra = 1
    fields = ["note", "author", "created_at"]
    readonly_fields = ["author", "created_at"]

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_internal=False)

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ── APPM back-office ─────────────────────────────────────────────

@admin.register(Complaint, site=appm_admin)
class ComplaintAdmin(admin.ModelAdmin):
    list_display  = ["complaint_id", "member_state", "complaint_type", "priority",
                     "status", "assigned_to", "created_at"]
    list_filter   = ["status", "complaint_type", "priority", "member_state"]
    search_fields = ["complaint_id", "title", "member_state__name"]
    readonly_fields = ["complaint_id", "status", "submitted_at",
                       "resolved_at", "created_at", "updated_at"]
    fieldsets = [
        ("Reference", {"fields": ["complaint_id", "status", "order", "member_state"]}),
        ("Details",   {"fields": [
            "complaint_type", "priority", "title", "description",
        ]}),
        ("Assignment", {"fields": ["submitted_by", "submitted_at", "assigned_to"]}),
        ("Resolution", {"fields": [
            "resolution_notes", "resolved_by", "resolved_at"
        ], "classes": ["collapse"]}),
        ("Audit",      {"fields": ["created_at", "updated_at"], "classes": ["collapse"]}),
    ]
    inlines = [CaseNoteInline]
    actions = [
        "investigate_action",
        "escalate_action",
        "resolve_action",
        "close_action",
    ]

    def _cs_check(self, request):
        return (request.user.groups.filter(name="appm_cs").exists()
                or request.user.is_superuser)

    @admin.action(description="🔍 Take for investigation (OPEN → UNDER_INVESTIGATION)")
    def investigate_action(self, request, queryset):
        if not self._cs_check(request):
            self.message_user(request,
                              "Only APPM CS may investigate complaints (BR-WF011-03).",
                              messages.ERROR)
            return
        updated = 0
        for cmp in queryset.filter(status=Complaint.Status.OPEN):
            cmp.take_for_investigation(assigned_to=request.user)
            cmp.save()
            updated += 1
        self.message_user(request, f"{updated} complaint(s) taken for investigation.",
                          messages.SUCCESS)

    @admin.action(description="🚨 Escalate complaint")
    def escalate_action(self, request, queryset):
        if not self._cs_check(request):
            self.message_user(request,
                              "Only APPM CS may escalate complaints (BR-WF011-03).",
                              messages.ERROR)
            return
        updated = 0
        for cmp in queryset.filter(
            status__in=[Complaint.Status.OPEN, Complaint.Status.UNDER_INVESTIGATION]
        ):
            cmp.escalate()
            cmp.save()
            updated += 1
        self.message_user(request, f"{updated} complaint(s) escalated.", messages.WARNING)

    @admin.action(description="✅ Resolve complaint (→ RESOLVED)")
    def resolve_action(self, request, queryset):
        if not self._cs_check(request):
            self.message_user(request,
                              "Only APPM CS may resolve complaints (BR-WF011-03).",
                              messages.ERROR)
            return
        updated, skipped = 0, 0
        for cmp in queryset.filter(
            status__in=[Complaint.Status.UNDER_INVESTIGATION, Complaint.Status.ESCALATED]
        ):
            if not cmp.resolution_notes:
                self.message_user(
                    request,
                    f"{cmp.complaint_id}: resolution_notes required before resolving (BR-WF011-05).",
                    messages.ERROR,
                )
                skipped += 1
                continue
            cmp.resolve(resolved_by=request.user)
            cmp.save()
            updated += 1
        if updated:
            self.message_user(request, f"{updated} complaint(s) resolved.", messages.SUCCESS)

    @admin.action(description="🔒 Close complaint (→ CLOSED)")
    def close_action(self, request, queryset):
        if not self._cs_check(request):
            self.message_user(request,
                              "Only APPM CS may close complaints (BR-WF011-03).",
                              messages.ERROR)
            return
        updated = 0
        for cmp in queryset.filter(
            status__in=[
                Complaint.Status.RESOLVED,
                Complaint.Status.UNDER_INVESTIGATION,
                Complaint.Status.ESCALATED,
            ]
        ):
            cmp.close()
            cmp.save()
            updated += 1
        self.message_user(request, f"{updated} complaint(s) closed.", messages.SUCCESS)


@admin.register(CaseNote, site=appm_admin)
class CaseNoteAdmin(admin.ModelAdmin):
    list_display  = ["complaint", "author", "is_internal", "created_at"]
    list_filter   = ["is_internal"]
    search_fields = ["complaint__complaint_id", "note"]
    readonly_fields = [f.name for f in CaseNote._meta.get_fields()
                       if hasattr(f, "name") and f.name not in ("id",)]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


# ── MS portal ────────────────────────────────────────────────────

@admin.register(Complaint, site=ms_portal)
class ComplaintMSAdmin(admin.ModelAdmin):
    list_display  = ["complaint_id", "complaint_type", "priority",
                     "status_badge", "created_at"]
    list_filter   = ["status", "complaint_type", "priority"]
    search_fields = ["complaint_id", "title"]
    readonly_fields = ["complaint_id", "status", "submitted_at",
                       "resolved_at", "resolution_notes",
                       "assigned_to", "created_at", "updated_at"]
    fieldsets = [
        ("Reference", {"fields": ["complaint_id", "status", "order"]}),
        ("Details",   {"fields": [
            "complaint_type", "priority", "title", "description",
        ]}),
        ("Resolution", {"fields": [
            "resolution_notes", "resolved_at"
        ], "classes": ["collapse"]}),
    ]
    inlines = [CaseNotePublicInline]

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if hasattr(request.user, "member_state") and request.user.member_state:
            return qs.filter(member_state=request.user.member_state)
        return qs.none()

    def save_model(self, request, obj, form, change):
        if not change:
            obj.member_state = request.user.member_state
            obj.submitted_by = request.user
            obj.submitted_at = __import__("django.utils.timezone", fromlist=["now"]).now()
        super().save_model(request, obj, form, change)

    def has_change_permission(self, request, obj=None):
        # MS may only edit OPEN complaints
        if obj and obj.status != Complaint.Status.OPEN:
            return False
        return True

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Status")
    def status_badge(self, obj):
        colours = {
            "OPEN":                "#0d6efd",
            "UNDER_INVESTIGATION": "#fd7e14",
            "ESCALATED":           "#dc3545",
            "RESOLVED":            "#198754",
            "CLOSED":              "#6c757d",
        }
        colour = colours.get(obj.status, "#6c757d")
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;'
            'border-radius:4px;font-size:0.8em">{}</span>',
            colour, obj.get_status_display()
        )
