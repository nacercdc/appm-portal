"""
members/tests/test_sprint1.py
Sprint 1 — FR-M01-001 to FR-M01-006, FR-M13-001 to FR-M13-004
"""
import pytest
from django.contrib.auth.models import Group
from django.test import Client
from django.contrib.admin.sites import AdminSite
from django.urls import reverse


@pytest.fixture(autouse=True)
def create_groups(db):
    for name in ["appm_admin", "appm_cs", "ms_admin", "ms_procurement",
                 "ms_finance", "ms_consignee", "ms_inspection", "ms_it",
                 "ms_authoriser", "appm_procurement", "appm_finance",
                 "appm_qa", "appm_senior"]:
        Group.objects.get_or_create(name=name)


@pytest.fixture
def ms_ke(db):
    from members.models import MemberState
    return MemberState.objects.create(name="Kenya", country="Kenya", region="East Africa")


@pytest.fixture
def ms_ng(db):
    from members.models import MemberState
    return MemberState.objects.create(name="Nigeria", country="Nigeria", region="West Africa")


@pytest.fixture
def appm_cs(db):
    from members.models import User
    u = User.objects.create_user("appm_cs_001", password="TestPass123!", is_appm_staff=True)
    u.groups.set([Group.objects.get(name="appm_cs")])
    return u


@pytest.fixture
def ms_admin_ke(db, ms_ke):
    from members.models import User
    u = User.objects.create_user("ms_admin_ke_001", password="TestPass123!",
                                  member_state=ms_ke, is_appm_staff=False)
    u.groups.set([Group.objects.get(name="ms_admin")])
    return u


@pytest.fixture
def ms_proc_ng(db, ms_ng):
    from members.models import User
    u = User.objects.create_user("ms_proc_ng_001", password="TestPass123!",
                                  member_state=ms_ng, is_appm_staff=False)
    u.groups.set([Group.objects.get(name="ms_procurement")])
    return u


# ── FR-M01-001: MS-ID auto-generated ────────────────────────────
class TestMSIDGeneration:
    def test_first_ms_gets_ms_001(self, ms_ke):
        assert ms_ke.ms_id == "MS-001"

    def test_second_ms_gets_different_id(self, ms_ke, ms_ng):
        """ms_id is sequential per PK; exact value depends on PG sequence."""
        assert ms_ng.ms_id != ms_ke.ms_id
        assert ms_ng.ms_id.startswith("MS-")

    def test_ms_id_immutable_on_update(self, ms_ke):
        original = ms_ke.ms_id
        ms_ke.name = "Kenya Updated"
        ms_ke.save()
        ms_ke.refresh_from_db()
        assert ms_ke.ms_id == original


# ── FR-M01-002: Status lifecycle ────────────────────────────────
class TestMemberStateStatus:
    def test_default_status_is_pending(self, ms_ke):
        from members.models import MemberState
        assert ms_ke.status == MemberState.Status.PENDING

    def test_appm_can_set_active(self, db, ms_ke):
        from members.models import MemberState
        ms_ke.status = MemberState.Status.ACTIVE
        ms_ke.save()
        ms_ke.refresh_from_db()
        assert ms_ke.status == MemberState.Status.ACTIVE


# ── FR-M01-004 / FR-M13-002: MS data isolation in portal ────────
class TestMSPortalIsolation:
    def test_ms_admin_sees_only_own_ms(self, db, ms_ke, ms_ng, ms_admin_ke):
        from members.models import MemberState
        from members.admin import MemberStateMSAdmin
        from appm.admin_sites import ms_portal

        admin_instance = MemberStateMSAdmin(MemberState, ms_portal)

        class FakeRequest:
            user = ms_admin_ke

        qs = admin_instance.get_queryset(FakeRequest())
        assert ms_ke in qs
        assert ms_ng not in qs

    def test_ms_user_cannot_see_other_ms_users(self, db, ms_ke, ms_ng, ms_admin_ke, ms_proc_ng):
        from members.models import User
        from members.admin import UserMSAdmin
        from appm.admin_sites import ms_portal

        admin_instance = UserMSAdmin(User, ms_portal)

        class FakeRequest:
            user = ms_admin_ke

        qs = admin_instance.get_queryset(FakeRequest())
        # ms_admin_ke themselves are in Kenya; ms_proc_ng is Nigeria — must not appear
        assert ms_proc_ng not in qs


# ── FR-M13-001: User invite (ADL-027) ───────────────────────────
class TestUserInvite:
    def test_must_change_password_defaults_true(self, db, ms_ke):
        from members.models import User
        u = User.objects.create_user("newuser", password="x", member_state=ms_ke)
        assert u.must_change_password is True


# ── FR-M13-003: MS-R07 cannot create users (only APPM-R06) ──────
class TestMSAdminCannotCreateUsers:
    def test_ms_admin_has_no_add_permission(self, db, ms_admin_ke):
        from members.models import User
        from members.admin import UserMSAdmin
        from appm.admin_sites import ms_portal

        admin_instance = UserMSAdmin(User, ms_portal)

        class FakeRequest:
            user = ms_admin_ke

        assert admin_instance.has_add_permission(FakeRequest()) is False


# ── AuditLog immutability ────────────────────────────────────────
class TestAuditLog:
    def test_cannot_update_audit_log(self, db, appm_cs):
        from notifications.models import AuditLog
        entry = AuditLog.objects.create(
            event_type="CREATE", entity_type="MemberState",
            entity_id="1", user=appm_cs,
        )
        with pytest.raises(PermissionError):
            entry.notes = "tampered"
            entry.save()

    def test_cannot_delete_audit_log(self, db, appm_cs):
        from notifications.models import AuditLog
        entry = AuditLog.objects.create(
            event_type="CREATE", entity_type="MemberState",
            entity_id="1", user=appm_cs,
        )
        with pytest.raises(PermissionError):
            entry.delete()
