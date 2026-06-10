"""
documents/admin.py
------------------
M16 — Document Management admin.

APPMAdminSite  (/admin/):
  DocumentAPPMAdmin   — full access; verify / reject / reopen actions
  DocumentVersionAPPMAdmin — inline on Document; read-only

MSPortalSite  (/portal/):
  DocumentMSAdmin     — own-MS docs only; submit action; no add when VERIFIED
"""
from django.contrib import admin, messages
from django.utils.html import format_html

from appm.admin_sites import appm_admin, ms_portal
from .models import Document, DocumentVersion, DocStatus


# ── Inline ────────────────────────────────────────────────────────────────────

class DocumentVersionInline(admin.TabularInline):
    model = DocumentVersion
    extra = 0
    fields = ("version_number", "file_name", "file_size_bytes", "mime_type",
              "uploaded_by", "uploaded_at", "notes")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ── APPM Admin ────────────────────────────────────────────────────────────────

@admin.register(Document, site=appm_admin)
class DocumentAPPMAdmin(admin.ModelAdmin):
    list_display  = (
        "doc_id", "title", "doc_type", "status", "member_state",
        "uploaded_by", "version_count", "is_confidential", "created_at",
    )
    list_filter   = ("status", "doc_type", "is_confidential", "member_state")
    search_fields = ("doc_id", "title", "entity_ref", "file_name")
    readonly_fields = (
        "doc_id", "status", "rejection_reason", "created_at", "updated_at",
        "version_count", "file_reference", "file_name", "file_size_bytes", "mime_type",
    )
    inlines = [DocumentVersionInline]
    actions = ["verify_action", "reject_action", "reopen_action"]

    fieldsets = (
        ("Identity", {
            "fields": ("doc_id", "title", "description", "doc_type", "is_confidential")
        }),
        ("Linked Entity", {
            "fields": ("entity_type", "entity_id", "entity_ref", "member_state", "uploaded_by")
        }),
        ("Current File", {
            "fields": ("file_reference", "file_name", "file_size_bytes", "mime_type")
        }),
        ("Status", {
            "fields": ("status", "rejection_reason", "created_at", "updated_at")
        }),
    )

    def version_count(self, obj):
        return obj.version_count
    version_count.short_description = "Versions"

    # ── Actions ───────────────────────────────────────────────────────────────

    @admin.action(description="✅ Verify selected documents")
    def verify_action(self, request, queryset):
        ok = 0
        for doc in queryset.filter(status=DocStatus.SUBMITTED):
            d = Document.objects.get(pk=doc.pk)
            d.verify()
            d.save()
            ok += 1
        self.message_user(request, f"{ok} document(s) verified.", messages.SUCCESS)

    @admin.action(description="❌ Reject selected documents")
    def reject_action(self, request, queryset):
        ok = 0
        for doc in queryset.filter(status__in=[DocStatus.SUBMITTED, DocStatus.VERIFIED]):
            d = Document.objects.get(pk=doc.pk)
            d.reject(reason="Rejected by APPM officer.")
            d.save()
            ok += 1
        self.message_user(request, f"{ok} document(s) rejected.", messages.WARNING)

    @admin.action(description="🔄 Reopen selected documents (reset to DRAFT)")
    def reopen_action(self, request, queryset):
        ok = 0
        for doc in queryset.filter(status__in=[DocStatus.REJECTED, DocStatus.SUBMITTED]):
            d = Document.objects.get(pk=doc.pk)
            d.reopen()
            d.save()
            ok += 1
        self.message_user(request, f"{ok} document(s) reopened.", messages.SUCCESS)


# ── MS Portal Admin ───────────────────────────────────────────────────────────

@admin.register(Document, site=ms_portal)
class DocumentMSAdmin(admin.ModelAdmin):
    list_display  = (
        "doc_id", "title", "doc_type", "status", "version_count",
        "is_confidential", "created_at",
    )
    list_filter   = ("status", "doc_type")
    search_fields = ("doc_id", "title", "entity_ref", "file_name")
    readonly_fields = (
        "doc_id", "status", "rejection_reason", "created_at", "updated_at",
        "version_count", "file_reference", "file_name", "file_size_bytes", "mime_type",
        "member_state",
    )
    inlines = [DocumentVersionInline]
    actions = ["submit_action"]

    fieldsets = (
        ("Identity", {
            "fields": ("doc_id", "title", "description", "doc_type")
        }),
        ("Linked Entity", {
            "fields": ("entity_type", "entity_id", "entity_ref", "member_state")
        }),
        ("Current File", {
            "fields": ("file_reference", "file_name", "file_size_bytes", "mime_type")
        }),
        ("Status", {
            "fields": ("status", "rejection_reason", "created_at", "updated_at")
        }),
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        ms = getattr(request.user, "member_state", None)
        if ms is None:
            return qs.none()
        # Hide confidential docs from MS users
        return qs.filter(member_state=ms, is_confidential=False)

    def has_add_permission(self, request):
        ms = getattr(request.user, "member_state", None)
        return ms is not None

    def has_change_permission(self, request, obj=None):
        if obj is None:
            return True
        # Cannot edit once VERIFIED or beyond
        return obj.status == DocStatus.DRAFT

    def has_delete_permission(self, request, obj=None):
        return False

    def version_count(self, obj):
        return obj.version_count
    version_count.short_description = "Versions"

    def save_model(self, request, obj, form, change):
        if not change:
            obj.member_state = request.user.member_state
            obj.uploaded_by = request.user
        super().save_model(request, obj, form, change)

    @admin.action(description="📤 Submit selected documents for verification")
    def submit_action(self, request, queryset):
        ms = getattr(request.user, "member_state", None)
        ok = skipped = 0
        for doc in queryset.filter(member_state=ms, status=DocStatus.DRAFT):
            if not doc.file_reference:
                skipped += 1
                continue
            d = Document.objects.get(pk=doc.pk)
            d.submit()
            d.save()
            ok += 1
        if ok:
            self.message_user(request, f"{ok} document(s) submitted.", messages.SUCCESS)
        if skipped:
            self.message_user(
                request,
                f"{skipped} document(s) skipped — no file attached.",
                messages.WARNING,
            )
