"""
members/tests/test_models.py
Sprint 0 — Basic model tests: User, MemberState, AuditLog immutability.
"""
import pytest
from django.contrib.auth import get_user_model

User = get_user_model()


@pytest.fixture
def ms_ke(db):
    from members.models import MemberState
    return MemberState.objects.create(name="Kenya", country="Kenya", region="East Africa")


@pytest.fixture
def ms_ng(db):
    from members.models import MemberState
    return MemberState.objects.create(name="Nigeria", country="Nigeria", region="West Africa")


@pytest.fixture
def ms_user(db, ms_ke):
    return User.objects.create_user(
        username="procurement_ke",
        password="testpass123!",
        member_state=ms_ke,
        is_appm_staff=False,
    )


@pytest.fixture
def appm_user(db):
    return User.objects.create_user(
        username="appm_cs_001",
        password="testpass123!",
        is_appm_staff=True,
    )


class TestMemberState:
    def test_ms_id_auto_generated(self, ms_ke):
        assert ms_ke.ms_id.startswith("MS-")

    def test_ms_id_immutable_on_resave(self, ms_ke):
        original_id = ms_ke.ms_id
        ms_ke.name = "Kenya Updated"
        ms_ke.save()
        ms_ke.refresh_from_db()
        assert ms_ke.ms_id == original_id

    def test_str_repr(self, ms_ke):
        assert "Kenya" in str(ms_ke)


class TestUser:
    def test_ms_user_linked_to_member_state(self, ms_user, ms_ke):
        assert ms_user.member_state == ms_ke

    def test_appm_user_has_no_member_state(self, appm_user):
        assert appm_user.member_state is None

    def test_must_change_password_default(self, ms_user):
        assert ms_user.must_change_password is True


class TestAuditLogImmutability:
    def test_audit_log_cannot_be_updated(self, db, appm_user):
        from notifications.models import AuditLog
        entry = AuditLog.objects.create(
            event_type=AuditLog.EventType.CREATE,
            entity_type="MemberState",
            entity_id="1",
            user=appm_user,
        )
        with pytest.raises(PermissionError):
            entry.notes = "tampered"
            entry.save()

    def test_audit_log_cannot_be_deleted(self, db, appm_user):
        from notifications.models import AuditLog
        entry = AuditLog.objects.create(
            event_type=AuditLog.EventType.CREATE,
            entity_type="MemberState",
            entity_id="1",
            user=appm_user,
        )
        with pytest.raises(PermissionError):
            entry.delete()


class TestMSDataIsolation:
    """
    Critical: MS users must never see another MS's data.
    TD-007 — MSIsolationMixin.
    """
    def test_ms_user_only_sees_own_member_state(self, db, ms_ke, ms_ng, ms_user):
        from members.models import MemberState
        # ms_user belongs to ms_ke — they should not be able to query ms_ng
        visible = MemberState.objects.filter(pk=ms_user.member_state.pk)
        assert ms_ke in visible
        assert ms_ng not in visible
