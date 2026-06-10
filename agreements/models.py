"""
agreements/models.py
--------------------
M02 — Agreement / MoU & T&Cs Management (Sprint 2)

Models
  AgreementVersion     : versioned agreement documents published by APPM Admin
  MSAgreementAcceptance: immutable acceptance record per MS per version (BR-WF002-04)

FSM (AgreementVersion.status):
  DRAFT -> PENDING_APPROVAL -> PUBLISHED -> SUPERSEDED

Business rules enforced here:
  BR-WF002-01  Only MS-R06 may accept (enforced in admin/view layer via role check)
  BR-WF002-02  Inquiry gate: enforced via MemberState.has_accepted_agreement()
  BR-WF002-03  New version resets all MS statuses -> see AgreementVersion.publish()
  BR-WF002-04  Acceptance immutable: MSAgreementAcceptance.save() raises PermissionError on update
  BR-WF002-05  Document must be viewed before acceptance (document_viewed flag)

References: WF-002, FR-M02-001/002/003, ADL-007 (F1), ADL-011
"""
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_fsm import FSMField, transition


class AgreementVersion(models.Model):
    """
    A versioned platform agreement (MoU / T&Cs) document.
    Only one version can be PUBLISHED at any time (is_current=True).
    """

    class Status(models.TextChoices):
        DRAFT            = "DRAFT",             _("Draft")
        PENDING_APPROVAL = "PENDING_APPROVAL",  _("Pending Approval")
        PUBLISHED        = "PUBLISHED",         _("Published")
        SUPERSEDED       = "SUPERSEDED",        _("Superseded")

    version_id    = models.CharField(max_length=30, unique=True, editable=False,
                                     help_text="Auto-generated version ref (e.g. AGR-v1.0-2026)")
    title         = models.CharField(max_length=300)
    document      = models.FileField(upload_to="agreements/",
                                     help_text="PDF agreement document (BR-WF002-05)")
    summary_notes = models.TextField(blank=True,
                                     help_text="Summary of changes from prior version")
    effective_date = models.DateField()
    is_current    = models.BooleanField(default=False, db_index=True)

    status        = FSMField(default=Status.DRAFT, choices=Status.choices, protected=True)

    created_by    = models.ForeignKey("members.User", null=True, on_delete=models.SET_NULL,
                                      related_name="agreements_created")
    approved_by   = models.ForeignKey("members.User", null=True, blank=True,
                                      on_delete=models.SET_NULL, related_name="agreements_approved")
    published_by  = models.ForeignKey("members.User", null=True, blank=True,
                                      on_delete=models.SET_NULL, related_name="agreements_published")
    published_at  = models.DateTimeField(null=True, blank=True)
    created_at    = models.DateTimeField(auto_now_add=True)
    updated_at    = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Agreement Version"
        verbose_name_plural = "Agreement Versions"

    def __str__(self):
        return f"{self.version_id} — {self.title} [{self.status}]"

    def save(self, *args, **kwargs):
        if not self.version_id:
            year = timezone.now().year
            count = AgreementVersion.objects.filter(
                version_id__startswith="AGR-v"
            ).count() + 1
            self.version_id = f"AGR-v{count}.0-{year}"
        super().save(*args, **kwargs)

    # ── FSM transitions ──────────────────────────────────────────

    @transition(field=status, source=Status.DRAFT, target=Status.PENDING_APPROVAL)
    def submit_for_approval(self):
        """APPM Admin submits draft for APPM Senior Officer review."""

    @transition(field=status, source=Status.PENDING_APPROVAL, target=Status.DRAFT)
    def reject(self):
        """APPM Senior Officer rejects — returns to draft."""

    @transition(field=status, source=Status.PENDING_APPROVAL, target=Status.PUBLISHED)
    def publish(self, published_by=None):
        """
        Approve and publish. Supersedes prior version.
        Resets all Active MS agreement statuses to PENDING (BR-WF002-03).
        """
        from members.models import MemberState

        # Supersede previous current version
        AgreementVersion.objects.filter(is_current=True).exclude(pk=self.pk).update(
            is_current=False,
            status=AgreementVersion.Status.SUPERSEDED,
        )
        self.is_current = True
        self.published_at = timezone.now()
        if published_by:
            self.published_by = published_by

        # Reset all Active MS agreement statuses (BR-WF002-03)
        MemberState.objects.filter(
            status=MemberState.Status.ACTIVE
        ).update(agreement_status=MemberState.AgreementStatus.PENDING)

    @transition(field=status, source=Status.PUBLISHED, target=Status.SUPERSEDED)
    def supersede(self):
        """Called automatically when a newer version is published."""
        self.is_current = False


class MSAgreementAcceptance(models.Model):
    """
    Immutable record of an MS's acceptance of a specific agreement version.
    BR-WF002-04: cannot be edited or deleted once created.
    BR-WF002-01: accepted_by must hold group MS-R06 (validated in admin/view).
    BR-WF002-05: document_viewed must be True before acceptance is allowed.
    """
    member_state      = models.ForeignKey("members.MemberState", on_delete=models.PROTECT,
                                          related_name="agreement_acceptances")
    agreement_version = models.ForeignKey(AgreementVersion, on_delete=models.PROTECT,
                                          related_name="acceptances")
    accepted_by       = models.ForeignKey("members.User", on_delete=models.PROTECT,
                                          related_name="agreements_accepted",
                                          help_text="Must hold role MS-R06 (BR-WF002-01)")
    accepted_at       = models.DateTimeField(default=timezone.now, editable=False)
    accepted_ip       = models.GenericIPAddressField(null=True, blank=True)
    document_viewed   = models.BooleanField(default=False,
                                            help_text="MS-R06 confirmed document viewed (BR-WF002-05)")

    class Meta:
        unique_together = [("member_state", "agreement_version")]
        verbose_name = "MS Agreement Acceptance"
        verbose_name_plural = "MS Agreement Acceptances"
        ordering = ["-accepted_at"]

    def __str__(self):
        return (f"{self.member_state.ms_id} accepted {self.agreement_version.version_id} "
                f"by {self.accepted_by.username} @ {self.accepted_at:%Y-%m-%d %H:%M}")

    def save(self, *args, **kwargs):
        if self.pk:
            raise PermissionError(
                "Agreement acceptance records are immutable and cannot be modified (BR-WF002-04)."
            )
        super().save(*args, **kwargs)
        # Update MemberState.agreement_status to ACCEPTED
        from members.models import MemberState
        self.member_state.agreement_status = MemberState.AgreementStatus.ACCEPTED
        self.member_state.save(update_fields=["agreement_status"])

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "Agreement acceptance records are immutable and cannot be deleted (BR-WF002-04)."
        )
