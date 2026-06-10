"""
planning/tests/test_sprint7.py
--------------------------------
Sprint 7 — M15 Procurement Planning Support tests.

Coverage targets:
  - PlanningCycle: auto-ID, close()
  - ProcurementPlan: auto-ID, FSM transitions (submit/approve/reject/reopen/activate/close/cancel)
  - ProcurementPlanItem: line-number auto-assign, unit_of_measure inherit, is_converted
  - ProcurementPlan.estimated_total, converted_items_count
  - MS portal: scoped to own member state
  - APPM admin actions: approve, reject, activate, close, convert_to_inquiry
  - MS portal admin action: submit (blocks empty plan)
"""
import pytest
from datetime import date
from decimal import Decimal
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.test import RequestFactory

from members.models import MemberState, User
from catalogue.models import ProductCategory, Product
from planning.models import PlanningCycle, ProcurementPlan, ProcurementPlanItem
from planning.admin import (
    ProcurementPlanAPPMAdmin, ProcurementPlanMSAdmin, PlanningCycleAdmin,
)
from appm.admin_sites import appm_admin, ms_portal


# ── Fixtures ─────────────────────────────────────────────────────

@pytest.fixture
def ms_ke(db):
    ms, _ = MemberState.objects.get_or_create(
        name="PlanTestKenya",
        defaults=dict(country="Kenya", region="East Africa",
                      base_currency="USD", status="ACTIVE",
                      agreement_status=MemberState.AgreementStatus.ACCEPTED),
    )
    return ms


@pytest.fixture
def ms_ng(db):
    ms, _ = MemberState.objects.get_or_create(
        name="PlanTestNigeria",
        defaults=dict(country="Nigeria", region="West Africa",
                      base_currency="USD", status="ACTIVE",
                      agreement_status=MemberState.AgreementStatus.ACCEPTED),
    )
    return ms


@pytest.fixture
def appm_cs_user(db):
    g, _ = Group.objects.get_or_create(name="appm_cs")
    u, _ = User.objects.get_or_create(
        username="plan_test_appm",
        defaults=dict(is_staff=True, is_active=True, is_appm_staff=True),
    )
    u.groups.add(g)
    return u


@pytest.fixture
def ms_proc_user(db, ms_ke):
    g, _ = Group.objects.get_or_create(name="ms_procurement")
    u, _ = User.objects.get_or_create(
        username="plan_test_ms_proc",
        defaults=dict(is_active=True, member_state=ms_ke),
    )
    u.groups.add(g)
    return u


@pytest.fixture
def product(db):
    cat, _ = ProductCategory.objects.get_or_create(
        name="PlanTestCat", defaults=dict(description="Test"))
    prod, _ = Product.objects.get_or_create(
        name="PlanTestProduct",
        defaults=dict(category=cat, unit_of_measure="Vial",
                      status=Product.Status.ACTIVE),
    )
    return prod


@pytest.fixture
def cycle(db, appm_cs_user):
    return PlanningCycle.objects.create(
        name="Annual 2026",
        cycle_type=PlanningCycle.CycleType.ANNUAL,
        year=2026,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
        created_by=appm_cs_user,
    )


@pytest.fixture
def draft_plan(db, ms_ke, cycle, ms_proc_user):
    return ProcurementPlan.objects.create(
        member_state=ms_ke,
        cycle=cycle,
        title="Kenya 2026 Procurement Plan",
        total_budget=Decimal("500000.00"),
        created_by=ms_proc_user,
    )


@pytest.fixture
def rf():
    return RequestFactory()


_MSG = type("M", (), {"add": lambda *a: None})()


# ── PlanningCycle ────────────────────────────────────────────────

@pytest.mark.django_db
def test_planning_cycle_auto_id(cycle):
    assert cycle.cycle_id.startswith("CYC-2026-")
    assert len(cycle.cycle_id.split("-")) == 3


@pytest.mark.django_db
def test_planning_cycle_default_open(cycle):
    assert cycle.status == PlanningCycle.Status.OPEN


@pytest.mark.django_db
def test_planning_cycle_close(cycle):
    cycle.close()
    cycle = PlanningCycle.objects.get(pk=cycle.pk)
    assert cycle.status == PlanningCycle.Status.CLOSED


# ── ProcurementPlan: auto-ID and FSM ────────────────────────────

@pytest.mark.django_db
def test_plan_auto_id(draft_plan):
    assert draft_plan.plan_id.startswith("PLN-")
    assert len(draft_plan.plan_id.split("-")) == 3


@pytest.mark.django_db
def test_plan_default_status_draft(draft_plan):
    assert draft_plan.status == ProcurementPlan.Status.DRAFT


@pytest.mark.django_db
def test_plan_submit(draft_plan):
    draft_plan.submit()
    draft_plan.save()
    p = ProcurementPlan.objects.get(pk=draft_plan.pk)
    assert p.status == ProcurementPlan.Status.SUBMITTED
    assert p.submitted_at is not None


@pytest.mark.django_db
def test_plan_approve(draft_plan):
    draft_plan.submit()
    draft_plan.save()
    draft_plan = ProcurementPlan.objects.get(pk=draft_plan.pk)
    draft_plan.approve()
    draft_plan.save()
    p = ProcurementPlan.objects.get(pk=draft_plan.pk)
    assert p.status == ProcurementPlan.Status.APPROVED
    assert p.approved_at is not None


@pytest.mark.django_db
def test_plan_reject_and_reopen(draft_plan):
    draft_plan.submit()
    draft_plan.save()
    draft_plan = ProcurementPlan.objects.get(pk=draft_plan.pk)
    draft_plan.reject(reason="Incomplete budget details.")
    draft_plan.save()
    p = ProcurementPlan.objects.get(pk=draft_plan.pk)
    assert p.status == ProcurementPlan.Status.REJECTED
    assert "Incomplete" in p.rejection_reason
    p.reopen()
    p.save()
    p = ProcurementPlan.objects.get(pk=p.pk)
    assert p.status == ProcurementPlan.Status.DRAFT


@pytest.mark.django_db
def test_plan_activate(draft_plan):
    draft_plan.submit()
    draft_plan.save()
    draft_plan = ProcurementPlan.objects.get(pk=draft_plan.pk)
    draft_plan.approve()
    draft_plan.save()
    draft_plan = ProcurementPlan.objects.get(pk=draft_plan.pk)
    draft_plan.activate()
    draft_plan.save()
    p = ProcurementPlan.objects.get(pk=draft_plan.pk)
    assert p.status == ProcurementPlan.Status.ACTIVE


@pytest.mark.django_db
def test_plan_cancel_from_approved(draft_plan):
    draft_plan.submit()
    draft_plan.save()
    draft_plan = ProcurementPlan.objects.get(pk=draft_plan.pk)
    draft_plan.approve()
    draft_plan.save()
    draft_plan = ProcurementPlan.objects.get(pk=draft_plan.pk)
    draft_plan.cancel()
    draft_plan.save()
    p = ProcurementPlan.objects.get(pk=draft_plan.pk)
    assert p.status == ProcurementPlan.Status.CANCELLED


@pytest.mark.django_db
def test_plan_close(draft_plan):
    draft_plan.submit()
    draft_plan.save()
    draft_plan = ProcurementPlan.objects.get(pk=draft_plan.pk)
    draft_plan.approve()
    draft_plan.save()
    draft_plan = ProcurementPlan.objects.get(pk=draft_plan.pk)
    draft_plan.activate()
    draft_plan.save()
    draft_plan = ProcurementPlan.objects.get(pk=draft_plan.pk)
    draft_plan.close()
    draft_plan.save()
    p = ProcurementPlan.objects.get(pk=draft_plan.pk)
    assert p.status == ProcurementPlan.Status.CLOSED


# ── ProcurementPlanItem ──────────────────────────────────────────

@pytest.mark.django_db
def test_plan_item_line_number_auto(draft_plan, product):
    item1 = ProcurementPlanItem.objects.create(
        plan=draft_plan, product=product, estimated_quantity=100)
    item2 = ProcurementPlanItem.objects.create(
        plan=draft_plan, product=product, estimated_quantity=200)
    assert item1.line_number == 1
    assert item2.line_number == 2


@pytest.mark.django_db
def test_plan_item_inherits_uom(draft_plan, product):
    item = ProcurementPlanItem.objects.create(
        plan=draft_plan, product=product, estimated_quantity=50)
    assert item.unit_of_measure == product.unit_of_measure


@pytest.mark.django_db
def test_plan_item_is_converted_false(draft_plan, product):
    item = ProcurementPlanItem.objects.create(
        plan=draft_plan, product=product, estimated_quantity=50)
    assert not item.is_converted


@pytest.mark.django_db
def test_plan_estimated_total(draft_plan, product):
    ProcurementPlanItem.objects.create(
        plan=draft_plan, product=product, estimated_quantity=100,
        estimated_budget=Decimal("10000.00"))
    ProcurementPlanItem.objects.create(
        plan=draft_plan, product=product, estimated_quantity=50,
        estimated_budget=Decimal("5000.00"))
    assert draft_plan.estimated_total == Decimal("15000.00")


# ── MS portal scoping ────────────────────────────────────────────

@pytest.mark.django_db
def test_ms_portal_plan_scoped(rf, ms_ke, ms_ng, cycle, ms_proc_user, appm_cs_user):
    """MS portal shows only own member-state plans."""
    own_plan = ProcurementPlan.objects.create(
        member_state=ms_ke, cycle=cycle, title="KE Plan",
        created_by=ms_proc_user)
    other_plan = ProcurementPlan.objects.create(
        member_state=ms_ng, cycle=cycle, title="NG Plan",
        created_by=appm_cs_user)
    request = rf.get("/")
    request.user = ms_proc_user
    admin_inst = ProcurementPlanMSAdmin(ProcurementPlan, ms_portal)
    qs = admin_inst.get_queryset(request)
    assert own_plan in qs
    assert other_plan not in qs


# ── APPM admin actions ───────────────────────────────────────────

@pytest.mark.django_db
def test_appm_approve_action(rf, draft_plan, appm_cs_user):
    draft_plan.submit()
    draft_plan.save()
    draft_plan = ProcurementPlan.objects.get(pk=draft_plan.pk)
    request = rf.post("/")
    request.user = appm_cs_user
    request._messages = _MSG
    admin_inst = ProcurementPlanAPPMAdmin(ProcurementPlan, appm_admin)
    admin_inst.approve_action(request, ProcurementPlan.objects.filter(pk=draft_plan.pk))
    p = ProcurementPlan.objects.get(pk=draft_plan.pk)
    assert p.status == ProcurementPlan.Status.APPROVED


@pytest.mark.django_db
def test_appm_reject_action(rf, draft_plan, appm_cs_user):
    draft_plan.submit()
    draft_plan.save()
    draft_plan = ProcurementPlan.objects.get(pk=draft_plan.pk)
    request = rf.post("/")
    request.user = appm_cs_user
    request._messages = _MSG
    admin_inst = ProcurementPlanAPPMAdmin(ProcurementPlan, appm_admin)
    admin_inst.reject_action(request, ProcurementPlan.objects.filter(pk=draft_plan.pk))
    p = ProcurementPlan.objects.get(pk=draft_plan.pk)
    assert p.status == ProcurementPlan.Status.REJECTED


@pytest.mark.django_db
def test_ms_portal_submit_blocked_empty_plan(rf, draft_plan, ms_proc_user):
    """Submit action must refuse a plan with no items."""
    request = rf.post("/")
    request.user = ms_proc_user
    request._messages = _MSG
    admin_inst = ProcurementPlanMSAdmin(ProcurementPlan, ms_portal)
    admin_inst.submit_action(request, ProcurementPlan.objects.filter(pk=draft_plan.pk))
    p = ProcurementPlan.objects.get(pk=draft_plan.pk)
    assert p.status == ProcurementPlan.Status.DRAFT  # unchanged


@pytest.mark.django_db
def test_appm_convert_to_inquiry_action(rf, draft_plan, appm_cs_user, product):
    """Convert active plan items to an Inquiry."""
    from inquiries.models import Inquiry
    ProcurementPlanItem.objects.create(
        plan=draft_plan, product=product, estimated_quantity=200,
        estimated_budget=Decimal("20000.00"))
    # Transition to ACTIVE
    draft_plan.submit(); draft_plan.save()
    draft_plan = ProcurementPlan.objects.get(pk=draft_plan.pk)
    draft_plan.approve(); draft_plan.save()
    draft_plan = ProcurementPlan.objects.get(pk=draft_plan.pk)
    draft_plan.activate(); draft_plan.save()
    request = rf.post("/")
    request.user = appm_cs_user
    request._messages = _MSG
    admin_inst = ProcurementPlanAPPMAdmin(ProcurementPlan, appm_admin)
    admin_inst.convert_to_inquiry_action(
        request, ProcurementPlan.objects.filter(pk=draft_plan.pk))
    # Check inquiry was created
    assert Inquiry.objects.filter(
        title__contains=draft_plan.plan_id).exists()
    # Check traceability link
    item = ProcurementPlanItem.objects.get(plan=draft_plan)
    assert item.is_converted
