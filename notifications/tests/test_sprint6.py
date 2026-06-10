"""
notifications/tests/test_sprint6.py
-------------------------------------
Sprint 6 — M12 Notifications + M14 UserInvite tests.

Coverage targets:
  - Notification creation and is_read lifecycle
  - AuditLog immutability
  - Notification mark-read admin action (APPM + MS portal)
  - UserInvite auto-token, expiry, is_valid, accept(), revoke()
  - UserInvite admin actions: send_invite, revoke, resend
"""
import pytest
from datetime import date
from django.contrib.auth.models import Group
from django.test import RequestFactory
from django.utils import timezone

from members.models import MemberState, User, UserInvite
from members.admin import UserAPPMAdmin, UserInviteAdmin
from notifications.models import AuditLog, Notification
from notifications.admin import NotificationAPPMAdmin, NotificationMSAdmin
from appm.admin_sites import appm_admin, ms_portal


# ── Fixtures ─────────────────────────────────────────────────────

@pytest.fixture
def ms_ke(db):
    ms, _ = MemberState.objects.get_or_create(
        name="NotifTestKenya",
        defaults=dict(country="Kenya", region="East Africa", base_currency="USD",
                      status="ACTIVE",
                      agreement_status=MemberState.AgreementStatus.ACCEPTED),
    )
    return ms


@pytest.fixture
def appm_admin_user(db):
    g, _ = Group.objects.get_or_create(name="appm_cs")
    u, _ = User.objects.get_or_create(
        username="notif_test_appm",
        defaults=dict(is_staff=True, is_active=True, is_appm_staff=True),
    )
    u.groups.add(g)
    return u


@pytest.fixture
def ms_user(db, ms_ke):
    u, _ = User.objects.get_or_create(
        username="notif_test_ms",
        defaults=dict(is_active=True, member_state=ms_ke),
    )
    return u


@pytest.fixture
def rf():
    return RequestFactory()


# ── Notification: creation and read lifecycle ─────────────────────

@pytest.mark.django_db
def test_notification_created_unread(ms_user):
    n = Notification.objects.create(
        recipient=ms_user,
        notification_type="ORDER_CONFIRMED",
        subject="Order confirmed",
        message="Your order ORD-2026-0001 is confirmed.",
    )
    assert not n.is_read
    assert n.read_at is None


@pytest.mark.django_db
def test_notification_mark_read(ms_user):
    n = Notification.objects.create(
        recipient=ms_user,
        notification_type="ORDER_CONFIRMED",
        subject="Order confirmed",
        message="Test.",
    )
    n.is_read = True
    n.read_at = timezone.now()
    n.save()
    n = Notification.objects.get(pk=n.pk)
    assert n.is_read
    assert n.read_at is not None


# ── AuditLog: immutability ────────────────────────────────────────

@pytest.mark.django_db
def test_audit_log_immutable_update(appm_admin_user):
    entry = AuditLog.objects.create(
        event_type=AuditLog.EventType.STATUS,
        entity_type="Order",
        entity_id="1",
        entity_ref="ORD-2026-0001",
        user=appm_admin_user,
    )
    entry.notes = "Modified"
    with pytest.raises(PermissionError):
        entry.save()


@pytest.mark.django_db
def test_audit_log_immutable_delete(appm_admin_user):
    entry = AuditLog.objects.create(
        event_type=AuditLog.EventType.CREATE,
        entity_type="Order",
        entity_id="1",
        entity_ref="ORD-2026-0001",
        user=appm_admin_user,
    )
    with pytest.raises(PermissionError):
        entry.delete()


# ── Notification admin: mark-read actions ────────────────────────

_MSG = type("M", (), {"add": lambda *a: None})()


@pytest.mark.django_db
def test_appm_mark_read_action(rf, appm_admin_user, ms_user):
    n = Notification.objects.create(
        recipient=ms_user,
        notification_type="TEST",
        subject="Test",
        message="Test.",
    )
    request = rf.post("/")
    request.user = appm_admin_user
    request._messages = _MSG
    admin_inst = NotificationAPPMAdmin(Notification, appm_admin)
    qs = Notification.objects.filter(pk=n.pk)
    admin_inst.mark_read_action(request, qs)
    n = Notification.objects.get(pk=n.pk)
    assert n.is_read
    assert n.read_at is not None


@pytest.mark.django_db
def test_appm_mark_unread_action(rf, appm_admin_user, ms_user):
    n = Notification.objects.create(
        recipient=ms_user,
        notification_type="TEST",
        subject="Test",
        message="Test.",
        is_read=True,
        read_at=timezone.now(),
    )
    request = rf.post("/")
    request.user = appm_admin_user
    request._messages = _MSG
    admin_inst = NotificationAPPMAdmin(Notification, appm_admin)
    qs = Notification.objects.filter(pk=n.pk)
    admin_inst.mark_unread_action(request, qs)
    n = Notification.objects.get(pk=n.pk)
    assert not n.is_read
    assert n.read_at is None


@pytest.mark.django_db
def test_ms_portal_notification_scoped(rf, ms_user, appm_admin_user):
    """MS portal only shows own notifications."""
    own = Notification.objects.create(
        recipient=ms_user, notification_type="T", subject="Own", message=".")
    other = Notification.objects.create(
        recipient=appm_admin_user, notification_type="T", subject="Other", message=".")
    request = rf.get("/")
    request.user = ms_user
    admin_inst = NotificationMSAdmin(Notification, ms_portal)
    qs = admin_inst.get_queryset(request)
    assert own in qs
    assert other not in qs


@pytest.mark.django_db
def test_ms_portal_mark_read_action(rf, ms_user):
    n = Notification.objects.create(
        recipient=ms_user, notification_type="T", subject="Test", message=".")
    request = rf.post("/")
    request.user = ms_user
    request._messages = _MSG
    admin_inst = NotificationMSAdmin(Notification, ms_portal)
    qs = Notification.objects.filter(pk=n.pk)
    admin_inst.mark_read_action(request, qs)
    n = Notification.objects.get(pk=n.pk)
    assert n.is_read


# ── UserInvite: model behaviour ───────────────────────────────────

@pytest.mark.django_db
def test_userinvite_auto_token(ms_user, appm_admin_user):
    invite = UserInvite.objects.create(user=ms_user, email=ms_user.email,
                                       created_by=appm_admin_user)
    assert invite.token
    assert len(invite.token) == 64  # 32-byte hex


@pytest.mark.django_db
def test_userinvite_default_status(ms_user, appm_admin_user):
    invite = UserInvite.objects.create(user=ms_user, email=ms_user.email,
                                       created_by=appm_admin_user)
    assert invite.status == UserInvite.Status.PENDING


@pytest.mark.django_db
def test_userinvite_is_valid(ms_user, appm_admin_user):
    invite = UserInvite.objects.create(user=ms_user, email=ms_user.email,
                                       created_by=appm_admin_user)
    assert invite.is_valid


@pytest.mark.django_db
def test_userinvite_expired_not_valid(ms_user, appm_admin_user):
    invite = UserInvite.objects.create(user=ms_user, email=ms_user.email,
                                       created_by=appm_admin_user)
    # Force expiry in the past
    invite.expires_at = timezone.now() - timezone.timedelta(days=1)
    invite.save(update_fields=["expires_at"])
    assert not invite.is_valid


@pytest.mark.django_db
def test_userinvite_revoke(ms_user, appm_admin_user):
    invite = UserInvite.objects.create(user=ms_user, email=ms_user.email,
                                       created_by=appm_admin_user)
    invite.revoke()
    invite = UserInvite.objects.get(pk=invite.pk)
    assert invite.status == UserInvite.Status.REVOKED
    assert not invite.is_valid


@pytest.mark.django_db
def test_userinvite_accept_assigns_group(ms_user, appm_admin_user):
    role_g, _ = Group.objects.get_or_create(name="ms_procurement")
    invite = UserInvite.objects.create(
        user=ms_user, email=ms_user.email,
        role_group=role_g, created_by=appm_admin_user,
    )
    invite.accept()
    invite = UserInvite.objects.get(pk=invite.pk)
    assert invite.status == UserInvite.Status.ACCEPTED
    assert ms_user.groups.filter(name="ms_procurement").exists()


# ── UserInvite admin actions ──────────────────────────────────────

@pytest.mark.django_db
def test_userinvite_admin_revoke_action(rf, ms_user, appm_admin_user):
    invite = UserInvite.objects.create(user=ms_user, email=ms_user.email,
                                       created_by=appm_admin_user)
    request = rf.post("/")
    request.user = appm_admin_user
    request._messages = _MSG
    admin_inst = UserInviteAdmin(UserInvite, appm_admin)
    qs = UserInvite.objects.filter(pk=invite.pk)
    admin_inst.revoke_action(request, qs)
    invite = UserInvite.objects.get(pk=invite.pk)
    assert invite.status == UserInvite.Status.REVOKED


@pytest.mark.django_db
def test_user_admin_send_invite_action(rf, ms_user, appm_admin_user):
    ms_user.email = "ms@test.example.com"
    ms_user.save()
    request = rf.post("/")
    request.user = appm_admin_user
    request._messages = _MSG
    admin_inst = UserAPPMAdmin(User, appm_admin)
    qs = User.objects.filter(pk=ms_user.pk)
    admin_inst.send_invite_action(request, qs)
    assert UserInvite.objects.filter(user=ms_user).exists()


@pytest.mark.django_db
def test_user_admin_deactivate_action(rf, ms_user, appm_admin_user):
    request = rf.post("/")
    request.user = appm_admin_user
    request._messages = _MSG
    admin_inst = UserAPPMAdmin(User, appm_admin)
    qs = User.objects.filter(pk=ms_user.pk)
    admin_inst.deactivate_action(request, qs)
    ms_user = User.objects.get(pk=ms_user.pk)
    assert not ms_user.is_active


@pytest.mark.django_db
def test_user_admin_cannot_self_deactivate(rf, appm_admin_user):
    """Admin cannot deactivate their own account."""
    request = rf.post("/")
    request.user = appm_admin_user
    request._messages = _MSG
    admin_inst = UserAPPMAdmin(User, appm_admin)
    qs = User.objects.filter(pk=appm_admin_user.pk)
    admin_inst.deactivate_action(request, qs)
    appm_admin_user = User.objects.get(pk=appm_admin_user.pk)
    assert appm_admin_user.is_active  # unchanged
