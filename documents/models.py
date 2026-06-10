"""
documents/models.py
-------------------
M16 — Document Management.

Two models:
  Document        — metadata + FSM lifecycle (DRAFT → SUBMITTED → VERIFIED / REJECTED)
  DocumentVersion — immutable version history; auto-incremented on each file replacement
"""
from django.conf import settings
from django.db import models
from django.utils import timezone
from django_fsm import FSMField, transition


# ── Helpers ─────────────────────────────────────────────────────────────────

def _next_doc_id():
    year = timezone.now().year
    prefix = f"DOC-{year}-"
    count = Document.objects.filter(doc_id__startswith=prefix).count()
    return f"{prefix}{count + 1:04d}"


# ── Choices ──────────────────────────────────────────────────────────────────

class DocType(models.TextChoices):
    MOU                = "MOU",             "Memorandum of Understanding"
    TNC                = "TNC",             "Terms & Conditions"
    PURCHASE_ORDER     = "PURCHASE_ORDER",  "Purchase Order"
    INVOICE            = "INVOICE",         "Invoice"
    PACKING_LIST       = "PACKING_LIST",    "Packing List"
    INSPECTION_CERT    = "INSPECTION_CERT", "Inspection Certificate"
    FUNDING_LETTER     = "FUNDING_LETTER",  "Funding Letter"
    PROOF_OF_DELIVERY  = "PROOF_OF_DELIVERY", "Proof of Delivery"
    PLAN               = "PLAN",            "Procurement Plan"
    COMPLAINT_EVIDENCE = "COMPLAINT_EVIDENCE", "Complaint Evidence"
    OTHER              = "OTHER",           "Other"


class DocStatus(models.TextChoices):
    DRAFT     = "DRAFT",     "Draft"
    SUBMITTED = "SUBMITTED", "Submitted"
    VERIFIED  = "VERIFIED",  "Verified"
    REJECTED  = "REJECTED",  "Rejected"


# ── Document ─────────────────────────────────────────────────────────────────

class Document(models.Model):
    """
    Central document registry.  Stores metadata; actual file lives in Azure Blob
    (or local in dev) — referenced by file_reference (path/URL string).
    """
    doc_id = models.CharField(max_length=20, unique=True, editable=False)

    title       = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    doc_type    = models.CharField(
        max_length=30, choices=DocType.choices, default=DocType.OTHER
    )

    # ── Generic link to the owning entity (Order, Shipment, Inquiry, etc.) ──
    entity_type = models.CharField(max_length=60, blank=True)   # e.g. "orders.Order"
    entity_id   = models.PositiveBigIntegerField(null=True, blank=True)
    entity_ref  = models.CharField(max_length=40, blank=True)   # human-readable ref

    # ── Ownership ────────────────────────────────────────────────────────────
    member_state = models.ForeignKey(
        "members.MemberState",
        on_delete=models.PROTECT,
        null=True, blank=True,
        related_name="documents",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="uploaded_documents",
    )

    # ── File metadata ────────────────────────────────────────────────────────
    file_reference = models.CharField(
        max_length=1000, blank=True,
        help_text="Azure Blob path or local file path"
    )
    file_name       = models.CharField(max_length=255, blank=True)
    file_size_bytes = models.PositiveBigIntegerField(null=True, blank=True)
    mime_type       = models.CharField(max_length=120, blank=True)

    # ── FSM status ───────────────────────────────────────────────────────────
    status = FSMField(
        default=DocStatus.DRAFT,
        choices=DocStatus.choices,
        protected=True,
    )
    rejection_reason = models.TextField(blank=True)

    # ── Access control ───────────────────────────────────────────────────────
    is_confidential = models.BooleanField(
        default=False,
        help_text="If True, only APPM staff can view this document in the portal"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["entity_type", "entity_id"], name="doc_entity_idx"),
            models.Index(fields=["member_state", "status"], name="doc_ms_status_idx"),
            models.Index(fields=["doc_type", "status"], name="doc_type_status_idx"),
        ]

    def __str__(self):
        return f"{self.doc_id} – {self.title}"

    def save(self, *args, **kwargs):
        if not self.doc_id:
            self.doc_id = _next_doc_id()
        super().save(*args, **kwargs)

    # ── FSM transitions ──────────────────────────────────────────────────────

    @transition(field=status, source=DocStatus.DRAFT, target=DocStatus.SUBMITTED)
    def submit(self):
        """Member-state submits document for APPM verification."""
        pass

    @transition(field=status, source=DocStatus.SUBMITTED, target=DocStatus.VERIFIED)
    def verify(self):
        """APPM officer marks document as verified."""
        pass

    @transition(
        field=status,
        source=[DocStatus.SUBMITTED, DocStatus.VERIFIED],
        target=DocStatus.REJECTED,
    )
    def reject(self, reason=""):
        """APPM officer rejects document, optionally providing a reason."""
        self.rejection_reason = reason

    @transition(
        field=status,
        source=[DocStatus.REJECTED, DocStatus.SUBMITTED],
        target=DocStatus.DRAFT,
    )
    def reopen(self):
        """Reset to DRAFT so a new version can be uploaded."""
        self.rejection_reason = ""

    # ── Convenience ──────────────────────────────────────────────────────────

    @property
    def current_version(self):
        return self.versions.order_by("-version_number").first()

    @property
    def version_count(self):
        return self.versions.count()

    def add_version(self, file_reference, file_name, uploaded_by, notes="",
                    file_size_bytes=None, mime_type=""):
        """
        Create a new DocumentVersion and update the document's own file metadata.
        Call this whenever a new file is uploaded.
        """
        next_ver = self.versions.count() + 1
        version = DocumentVersion.objects.create(
            document=self,
            version_number=next_ver,
            file_reference=file_reference,
            file_name=file_name,
            uploaded_by=uploaded_by,
            notes=notes,
            file_size_bytes=file_size_bytes,
            mime_type=mime_type,
        )
        # Mirror to the parent so admin/query can see current file without a join
        self.file_reference = file_reference
        self.file_name = file_name
        if file_size_bytes is not None:
            self.file_size_bytes = file_size_bytes
        if mime_type:
            self.mime_type = mime_type
        self.save(update_fields=[
            "file_reference", "file_name", "file_size_bytes", "mime_type", "updated_at"
        ])
        return version


# ── DocumentVersion ───────────────────────────────────────────────────────────

class DocumentVersion(models.Model):
    """
    Immutable version record.  Once created, contents must not change —
    save() raises PermissionError if called on an existing instance.
    """
    document       = models.ForeignKey(
        Document, on_delete=models.CASCADE, related_name="versions"
    )
    version_number = models.PositiveIntegerField()
    file_reference = models.CharField(max_length=1000)
    file_name      = models.CharField(max_length=255, blank=True)
    file_size_bytes = models.PositiveBigIntegerField(null=True, blank=True)
    mime_type      = models.CharField(max_length=120, blank=True)
    uploaded_by    = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="document_versions",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    notes       = models.TextField(blank=True)

    class Meta:
        ordering = ["-version_number"]
        unique_together = [("document", "version_number")]

    def __str__(self):
        return f"{self.document.doc_id} v{self.version_number}"

    def save(self, *args, **kwargs):
        if self.pk:
            raise PermissionError(
                "DocumentVersion records are immutable. Create a new version instead."
            )
        super().save(*args, **kwargs)
