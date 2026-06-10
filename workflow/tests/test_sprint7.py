"""
workflow/tests/test_sprint7.py
--------------------------------
Sprint 7 — WorkflowTask layer tests.

Coverage targets:
  - WorkflowTask creation defaults (PENDING)
  - complete() sets status, completed_at, completed_by
  - cancel() sets status CANCELLED
  - is_overdue: overdue if due_date < today and PENDING
  - APPM admin: complete_action, cancel_action
  - MS portal: scoped to assignee / assignee_group; no add/delete
"""
import pytest
from datetime import date, timedelta
from django.contrib.auth.models import Group
from django.test import RequestFactory
from django.utils import timezone

from members.models import MemberState, User
from workflow.models import WorkflowTask
from workflow.admin import WorkflowTaskAPPMAdmin, WorkflowTaskMSAdmin
from appm.admin_sites import appm_admin, ms_portal


# ── Fixtures ─────────────────────────────────────────────────────

@pytest.fixture
def appm_user(db):
    g, _ = Group.objects.get_or_create(name="appm_cs")
    u, _ = User.objects.get_or_create(
        username="wf_test_appm",
        defaults=dict(is_staff=True, is_active=True, is_appm_staff=True),
    )
    u.groups.add(g)
    return u


@pytest.fixture
def ms_ke(db):
    ms, _ = MemberState.objects.get_or_create(
        name="WFTestKenya",
        defaults=dict(country="Kenya", region="East Africa",
                      base_currency="USD", status="ACTIVE",
                      agreement_status=MemberState.AgreementStatus.ACCEPTED),
    )
    return ms


@pytest.fixture
def ms_user(db, ms_ke):
    u, _ = User.objects.get_or_create(
        username="wf_test_ms",
        defaults=dict(is_active=True, member_state=ms_ke),
    )
    return u


@pytest.fixture
def rf():
    return RequestFactory()


_MSG = type("M", (), {"add": lambda *a: None})()


# ── WorkflowTask model ───────────────────────────────────────────

@pytest.mark.django_db
def test_task_default_status_pending(appm_user):
    task = WorkflowTask.objects.create(
        entity_type="ProcurementPlan",
        entity_id="PLN-2026-0001",
        task_type=WorkflowTask.TaskType.APPROVE,
        title="Approve Kenya 2026 plan",
        assignee=appm_user,
    )
    assert task.status == WorkflowTask.Status.PENDING


@pytest.mark.django_db
def test_task_complete(appm_user):
    task = WorkflowTask.objects.create(
        entity_type="ProcurementPlan",
        entity_id="PLN-2026-0001",
        task_type=WorkflowTask.TaskType.APPROVE,
        title="Approve plan",
        assignee=appm_user,
    )
    task.complete(user=appm_user, notes="Approved after review.")
    task = WorkflowTask.objects.get(pk=task.pk)
    assert task.status == WorkflowTask.Status.DONE
    assert task.completed_at is not None
    assert task.completed_by == appm_user


@pytest.mark.django_db
def test_task_cancel(appm_user):
    task = WorkflowTask.objects.create(
        entity_type="Order",
        entity_id="ORD-2026-0001",
        task_type=WorkflowTask.TaskType.CONFIRM,
        title="Confirm order",
        assignee=appm_user,
    )
    task.cancel(notes="No longer needed.")
    task = WorkflowTask.objects.get(pk=task.pk)
    assert task.status == WorkflowTask.Status.CANCELLED


@pytest.mark.django_db
def test_task_is_overdue_true(appm_user):
    task = WorkflowTask.objects.create(
        entity_type="ProcurementPlan",
        entity_id="PLN-2026-0001",
        task_type=WorkflowTask.TaskType.REVIEW,
        title="Review plan",
        assignee=appm_user,
        due_date=date.today() - timedelta(days=1),
    )
    assert task.is_overdue


@pytest.mark.django_db
def test_task_is_overdue_false_future(appm_user):
    task = WorkflowTask.objects.create(
        entity_type="ProcurementPlan",
        entity_id="PLN-2026-0001",
        task_type=WorkflowTask.TaskType.REVIEW,
        title="Review plan",
        assignee=appm_user,
        due_date=date.today() + timedelta(days=7),
    )
    assert not task.is_overdue


@pytest.mark.django_db
def test_task_not_overdue_when_done(appm_user):
    task = WorkflowTask.objects.create(
        entity_type="ProcurementPlan",
        entity_id="PLN-2026-0001",
        task_type=WorkflowTask.TaskType.REVIEW,
        title="Review plan",
        assignee=appm_user,
        due_date=date.today() - timedelta(days=1),
        status=WorkflowTask.Status.DONE,
    )
    assert not task.is_overdue


# ── APPM admin actions ───────────────────────────────────────────

@pytest.mark.django_db
def test_appm_complete_action(rf, appm_user, ms_user):
    task = WorkflowTask.objects.create(
        entity_type="ProcurementPlan",
        entity_id="PLN-2026-0001",
        task_type=WorkflowTask.TaskType.APPROVE,
        title="Approve plan",
        assignee=appm_user,
    )
    request = rf.post("/")
    request.user = appm_user
    request._messages = _MSG
    admin_inst = WorkflowTaskAPPMAdmin(WorkflowTask, appm_admin)
    admin_inst.complete_action(request, WorkflowTask.objects.filter(pk=task.pk))
    task = WorkflowTask.objects.get(pk=task.pk)
    assert task.status == WorkflowTask.Status.DONE


@pytest.mark.django_db
def test_appm_cancel_action(rf, appm_user):
    task = WorkflowTask.objects.create(
        entity_type="Order",
        entity_id="ORD-2026-0001",
        task_type=WorkflowTask.TaskType.CONFIRM,
        title="Confirm order",
        assignee=appm_user,
    )
    request = rf.post("/")
    request.user = appm_user
    request._messages = _MSG
    admin_inst = WorkflowTaskAPPMAdmin(WorkflowTask, appm_admin)
    admin_inst.cancel_action(request, WorkflowTask.objects.filter(pk=task.pk))
    task = WorkflowTask.objects.get(pk=task.pk)
    assert task.status == WorkflowTask.Status.CANCELLED


# ── MS portal scoping ────────────────────────────────────────────

@pytest.mark.django_db
def test_ms_portal_tasks_scoped_to_assignee(rf, ms_user, appm_user):
    own = WorkflowTask.objects.create(
        entity_type="ProcurementPlan", entity_id="PLN-2026-0001",
        task_type=WorkflowTask.TaskType.SUBMIT, title="Submit plan",
        assignee=ms_user,
    )
    other = WorkflowTask.objects.create(
        entity_type="Order", entity_id="ORD-2026-0001",
        task_type=WorkflowTask.TaskType.CONFIRM, title="Confirm order",
        assignee=appm_user,
    )
    request = rf.get("/")
    request.user = ms_user
    admin_inst = WorkflowTaskMSAdmin(WorkflowTask, ms_portal)
    qs = admin_inst.get_queryset(request)
    assert own in qs
    assert other not in qs


@pytest.mark.django_db
def test_ms_portal_tasks_scoped_to_group(rf, ms_user):
    group, _ = Group.objects.get_or_create(name="ms_procurement")
    ms_user.groups.add(group)
    group_task = WorkflowTask.objects.create(
        entity_type="ProcurementPlan", entity_id="PLN-2026-0001",
        task_type=WorkflowTask.TaskType.SUBMIT, title="Submit plan",
        assignee_group=group,
    )
    request = rf.get("/")
    request.user = ms_user
    admin_inst = WorkflowTaskMSAdmin(WorkflowTask, ms_portal)
    qs = admin_inst.get_queryset(request)
    assert group_task in qs


@pytest.mark.django_db
def test_ms_portal_no_add(rf, ms_user):
    request = rf.get("/")
    request.user = ms_user
    admin_inst = WorkflowTaskMSAdmin(WorkflowTask, ms_portal)
    assert not admin_inst.has_add_permission(request)


@pytest.mark.django_db
def test_ms_portal_no_delete(rf, ms_user):
    request = rf.get("/")
    request.user = ms_user
    admin_inst = WorkflowTaskMSAdmin(WorkflowTask, ms_portal)
    assert not admin_inst.has_delete_permission(request)
