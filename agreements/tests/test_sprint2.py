"""
agreements/tests/test_sprint2.py
---------------------------------
Sprint 2 — M02 Agreement / MoU & T&Cs Management

Covers:
  FR-M02-001  Publish Agreement / T&Cs Version
  FR-M02-002  MS Agreement Acceptance (BR-WF002-01 / 04 / 05)
  FR-M02-003  Agreement History and Status View
  BR-WF002-02 Inquiry gate: has_accepted_agreement()
  BR-WF002-03 New version resets all Active MS to PENDING
  BR-WF002-04 Acceptance records are immutable
  ADL-011     MS-R06 exclusive acceptance right
"""
import pytest
from django.contrib.auth.models import Group
from django.utils import timezone


# ── Fixtures ─────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def create_groups(db):
    for name in ["MS-R06", "MS-R07", "MS-R01", "APPM-R01", "APPM-R06",
                 "appm_admin", "appm_cs", "appm_senior",
                 "ms_admin", "ms_procurement", "ms_authoriser"]:
        Group.objects.get_or_create(name=name)


@pytest.fixture
def ms_ke(db):
    from members.models import MemberState
    return MemberState.objects.create(
        name="Kenya", country="Kenya", region="East Africa",
        status="ACTIVE",
    )


@pytest.fixture
def ms_ng(db):
    from members.models import MemberState
    return MemberState.objects.create(
        name="Nigeria", country="Nigeria", region="West Africa",
        status="ACTIVE",
    )


@pytest.fixture
def ms_sn(db):
    """Senegal — PENDING status (agreement not yet accepted)."""
    from members.models import MemberState
    return MemberState.objects.create(
        name="Senegal", country="Senegal", region="West Africa",
        status="PENDING",
    )


@pytest.fixture
def appm_admin_user(db):
    from members.models import User
    u = User.objects.create_user("appm_admin_001", password="TestPass123!", is_appm_staff=True)
    u.groups.set([Group.objects.get(name="appm_admin")])
    return u


@pytest.fixture
def ms_r06_ke(db, ms_ke):
    """MS-R06 Senior Authorising Officer for Kenya."""
    from members.models import User
    u = User.objects.create_user("ke_auth_001", password="TestPass123!", member_state=ms_ke)
    u.groups.set([Group.objects.get(name="MS-R06")])
    return u


@pytest.fixture
def ms_r07_ke(db, ms_ke):
    """MS-R07 MS Administrator for Kenya."""
    from members.models import User
    u = User.objects.create_user("ke_admin_001", password="TestPass123!", member_state=ms_ke)
    u.groups.set([Group.objects.get(name="MS-R07")])
    return u


@pytest.fixture
def ms_r01_ke(db, ms_ke):
    """MS-R01 Procurement Officer for Kenya — NOT allowed to accept (BR-WF002-01)."""
    from members.models import User
    u = User.objects.create_user("ke_proc_001", password="TestPass123!", member_state=ms_ke)
    u.groups.set([Group.objects.get(name="MS-R01")])
    return u


@pytest.fixture
def draft_agreement(db, appm_admin_user):
    from agreements.models import AgreementVersion
    return AgreementVersion.objects.create(
        title="APPM Platform Agreement 2026",
        document="agreements/test.pdf",
        effective_date="2026-01-01",
        created_by=appm_admin_user,
    )


@pytest.fixture
def published_agreement(db, appm_admin_user):
    """A fully published agreement (bypassing FSM for fixture simplicity)."""
    from agreements.models import AgreementVersion
    agr = AgreementVersion.objects.create(
        title="APPM Platform Agreement 2026",
        document="agreements/test.pdf",
        effective_date="2026-01-01",
        is_current=True,
        status="PUBLISHED",
        published_at=timezone.now(),
        published_by=appm_admin_user,
        created_by=appm_admin_user,
    )
    return agr


# ── FR-M02-001: AgreementVersion model ───────────────────────────

class TestAgreementVersion:

    def test_version_id_auto_generated(self, draft_agreement):
        assert draft_agreement.version_id.startswith("AGR-v")

    def test_version_id_includes_year(self, draft_agreement):
        year = str(timezone.now().year)
        assert year in draft_agreement.version_id

    def test_version_id_unique(self, db, appm_admin_user):
        from agreements.models import AgreementVersion
        a1 = AgreementVersion.objects.create(
            title="v1", document="agreements/t1.pdf",
            effective_date="2026-01-01", created_by=appm_admin_user,
        )
        a2 = AgreementVersion.objects.create(
            title="v2", document="agreements/t2.pdf",
            effective_date="2026-06-01", created_by=appm_admin_user,
        )
        assert a1.version_id != a2.version_id

    def test_default_status_is_draft(self, draft_agreement):
        assert draft_agreement.status == "DRAFT"

    def test_is_current_defaults_false(self, draft_agreement):
        assert draft_agreement.is_current is False

    def test_str_repr(self, draft_agreement):
        assert draft_agreement.version_id in str(draft_agreement)
        assert "DRAFT" in str(draft_agreement)


# ── FSM: AgreementVersion transitions ────────────────────────────

class TestAgreementVersionFSM:

    def test_submit_for_approval(self, draft_agreement):
        draft_agreement.submit_for_approval()
        draft_agreement.save()
        assert draft_agreement.status == "PENDING_APPROVAL"

    def test_reject_returns_to_draft(self, draft_agreement):
        draft_agreement.submit_for_approval()
        draft_agreement.save()
        draft_agreement.reject()
        draft_agreement.save()
        assert draft_agreement.status == "DRAFT"

    def test_publish_sets_is_current(self, draft_agreement):
        draft_agreement.submit_for_approval()
        draft_agreement.save()
        draft_agreement.publish()
        draft_agreement.save()
        assert draft_agreement.status == "PUBLISHED"
        assert draft_agreement.is_current is True

    def test_publish_sets_published_at(self, draft_agreement):
        draft_agreement.submit_for_approval()
        draft_agreement.save()
        draft_agreement.publish()
        draft_agreement.save()
        assert draft_agreement.published_at is not None

    def test_publish_supersedes_prior_version(self, db, appm_admin_user):
        from agreements.models import AgreementVersion
        # Create and publish v1
        v1 = AgreementVersion.objects.create(
            title="v1", document="agreements/v1.pdf",
            effective_date="2026-01-01", created_by=appm_admin_user,
            status="PUBLISHED", is_current=True, published_at=timezone.now(),
        )
        # Create and publish v2
        v2 = AgreementVersion.objects.create(
            title="v2", document="agreements/v2.pdf",
            effective_date="2026-06-01", created_by=appm_admin_user,
            status="PENDING_APPROVAL",
        )
        v2.publish()
        v2.save()
        from agreements.models import AgreementVersion as AV
        v1 = AV.objects.get(pk=v1.pk)
        v2 = AV.objects.get(pk=v2.pk)
        assert v1.is_current is False
        assert v2.is_current is True

    def test_publish_resets_active_ms_to_pending(self, db, ms_ke, ms_ng, appm_admin_user):
        """BR-WF002-03: all Active MS agreement_status must reset to PENDING."""
        from agreements.models import AgreementVersion, MSAgreementAcceptance
        from members.models import MemberState

        # Manually set both MS as already ACCEPTED
        MemberState.objects.filter(pk__in=[ms_ke.pk, ms_ng.pk]).update(
            agreement_status="ACCEPTED"
        )

        v = AgreementVersion.objects.create(
            title="v-new", document="agreements/v-new.pdf",
            effective_date="2026-06-01", created_by=appm_admin_user,
            status="PENDING_APPROVAL",
        )
        v.publish()
        v.save()

        ms_ke.refresh_from_db()
        ms_ng.refresh_from_db()
        assert ms_ke.agreement_status == "PENDING"
        assert ms_ng.agreement_status == "PENDING"

    def test_cannot_publish_from_draft_directly(self, draft_agreement):
        """FSM protected=True: cannot skip PENDING_APPROVAL."""
        from django_fsm import TransitionNotAllowed
        with pytest.raises(TransitionNotAllowed):
            draft_agreement.publish()

    def test_cannot_skip_to_superseded(self, draft_agreement):
        from django_fsm import TransitionNotAllowed
        with pytest.raises(TransitionNotAllowed):
            draft_agreement.supersede()


# ── FR-M02-002: MSAgreementAcceptance ────────────────────────────

class TestMSAgreementAcceptance:

    def test_acceptance_creates_record(self, db, ms_ke, ms_r06_ke, published_agreement):
        from agreements.models import MSAgreementAcceptance
        acc = MSAgreementAcceptance.objects.create(
            member_state=ms_ke,
            agreement_version=published_agreement,
            accepted_by=ms_r06_ke,
            accepted_ip="192.168.1.1",
            document_viewed=True,
        )
        assert acc.pk is not None
        assert acc.accepted_ip == "192.168.1.1"

    def test_acceptance_sets_ms_agreement_status_accepted(
            self, db, ms_ke, ms_r06_ke, published_agreement):
        """Saving acceptance automatically updates MemberState.agreement_status."""
        from agreements.models import MSAgreementAcceptance
        MSAgreementAcceptance.objects.create(
            member_state=ms_ke,
            agreement_version=published_agreement,
            accepted_by=ms_r06_ke,
            document_viewed=True,
        )
        ms_ke.refresh_from_db()
        assert ms_ke.agreement_status == "ACCEPTED"

    def test_acceptance_immutable_on_update(self, db, ms_ke, ms_r06_ke, published_agreement):
        """BR-WF002-04: no modifications after creation."""
        from agreements.models import MSAgreementAcceptance
        acc = MSAgreementAcceptance.objects.create(
            member_state=ms_ke,
            agreement_version=published_agreement,
            accepted_by=ms_r06_ke,
            document_viewed=True,
        )
        with pytest.raises(PermissionError):
            acc.accepted_ip = "10.0.0.1"
            acc.save()

    def test_acceptance_immutable_on_delete(self, db, ms_ke, ms_r06_ke, published_agreement):
        """BR-WF002-04: deletion also blocked."""
        from agreements.models import MSAgreementAcceptance
        acc = MSAgreementAcceptance.objects.create(
            member_state=ms_ke,
            agreement_version=published_agreement,
            accepted_by=ms_r06_ke,
            document_viewed=True,
        )
        with pytest.raises(PermissionError):
            acc.delete()

    def test_unique_per_ms_per_version(self, db, ms_ke, ms_r06_ke, published_agreement):
        """Each MS can only accept a given version once."""
        from agreements.models import MSAgreementAcceptance
        from django.db import IntegrityError
        MSAgreementAcceptance.objects.create(
            member_state=ms_ke,
            agreement_version=published_agreement,
            accepted_by=ms_r06_ke,
            document_viewed=True,
        )
        with pytest.raises(Exception):  # IntegrityError or PermissionError
            MSAgreementAcceptance.objects.create(
                member_state=ms_ke,
                agreement_version=published_agreement,
                accepted_by=ms_r06_ke,
                document_viewed=True,
            )

    def test_str_repr(self, db, ms_ke, ms_r06_ke, published_agreement):
        from agreements.models import MSAgreementAcceptance
        acc = MSAgreementAcceptance.objects.create(
            member_state=ms_ke,
            agreement_version=published_agreement,
            accepted_by=ms_r06_ke,
            document_viewed=True,
        )
        assert ms_ke.ms_id in str(acc)


# ── FR-M02-002 / BR-WF002-02: Inquiry gate ───────────────────────

class TestAgreementGate:

    def test_ms_pending_has_not_accepted(self, ms_ke):
        assert ms_ke.has_accepted_agreement() is False

    def test_ms_accepted_returns_true(self, db, ms_ke):
        from members.models import MemberState
        ms_ke.agreement_status = MemberState.AgreementStatus.ACCEPTED
        ms_ke.save()
        assert ms_ke.has_accepted_agreement() is True

    def test_sn_pending_blocks_inquiry(self, ms_sn):
        """Senegal demo scenario: still PENDING → gate active."""
        assert ms_sn.has_accepted_agreement() is False


# ── Admin layer: MS portal accept action ─────────────────────────

class TestAgreementAdminPortal:

    def _make_request(self, user):
        from django.test import RequestFactory
        rf = RequestFactory()
        request = rf.post("/portal/agreements/agreementversion/")
        request.user = user
        request.META["REMOTE_ADDR"] = "127.0.0.1"
        # Add message framework middleware
        from django.contrib.messages.storage.fallback import FallbackStorage
        request.session = {}
        request._messages = FallbackStorage(request)
        return request

    def test_ms_r06_can_accept(self, db, ms_ke, ms_r06_ke, published_agreement):
        from agreements.admin import AgreementVersionMSAdmin
        from agreements.models import AgreementVersion, MSAgreementAcceptance
        from appm.admin_sites import ms_portal

        admin = AgreementVersionMSAdmin(AgreementVersion, ms_portal)
        request = self._make_request(ms_r06_ke)

        admin.accept_agreement(request, AgreementVersion.objects.filter(pk=published_agreement.pk))
        assert MSAgreementAcceptance.objects.filter(
            member_state=ms_ke, agreement_version=published_agreement
        ).exists()

    def test_non_ms_r06_cannot_accept(self, db, ms_ke, ms_r01_ke, published_agreement):
        """BR-WF002-01: MS-R01 (procurement officer) must be blocked."""
        from agreements.admin import AgreementVersionMSAdmin
        from agreements.models import AgreementVersion, MSAgreementAcceptance
        from appm.admin_sites import ms_portal

        admin = AgreementVersionMSAdmin(AgreementVersion, ms_portal)
        request = self._make_request(ms_r01_ke)

        admin.accept_agreement(request, AgreementVersion.objects.filter(pk=published_agreement.pk))
        assert not MSAgreementAcceptance.objects.filter(
            member_state=ms_ke, agreement_version=published_agreement
        ).exists()

    def test_double_accept_is_idempotent(self, db, ms_ke, ms_r06_ke, published_agreement):
        """Accepting twice does not raise — shows info message instead."""
        from agreements.admin import AgreementVersionMSAdmin
        from agreements.models import AgreementVersion, MSAgreementAcceptance
        from appm.admin_sites import ms_portal

        admin = AgreementVersionMSAdmin(AgreementVersion, ms_portal)
        request = self._make_request(ms_r06_ke)
        qs = AgreementVersion.objects.filter(pk=published_agreement.pk)

        admin.accept_agreement(request, qs)
        admin.accept_agreement(request, qs)  # second call — should not raise

        assert MSAgreementAcceptance.objects.filter(
            member_state=ms_ke, agreement_version=published_agreement
        ).count() == 1
