"""
complaints/tests/test_sprint5.py
----------------------------------
Sprint 5 — M11 Complaints & Case Management tests.

Coverage targets:
  - Complaint auto-ID, default status
  - FSM: OPEN->UNDER_INVESTIGATION->RESOLVED->CLOSED
  - FSM: escalation path OPEN->ESCALATED->RESOLVED->CLOSED
  - FSM guards (invalid transitions raise)
  - CaseNote immutability (BR-WF011-04)
  - APPM admin actions: investigate, escalate, resolve (with/without notes), close
  - BR-WF011-03: only appm_cs may investigate/resolve/close
  - BR-WF011-05: resolve blocked without resolution_notes
  - MS portal: scoped to own MS, edit only OPEN, no delete
"""
import pytest
from datetime import date
from decimal import Decimal
from django.contrib.auth.models import Group
from django.test import RequestFactory
from django_fsm import TransitionNotAllowed

from members.models import MemberState, User
from catalogue.models import ProductCategory, Product
from inquiries.models import Inquiry, InquiryLineItem
from quotations.models import Quotation, QuotationLineItem
from orders.models import Order
from complaints.models import Complaint, CaseNote
from complaints.admin import ComplaintAdmin, ComplaintMSAdmin
from appm.admin_sites import appm_admin, ms_portal


# ── Fixtures ─────────────────────────────────────────────────────

@pytest.fixture
def ms_ke(db):
    ms, _ = MemberState.objects.get_or_create(
        name="CmpTestKenya",
        defaults=dict(
            country="Kenya", region="East Africa", base_currency="USD",
            status="ACTIVE",
            agreement_status=MemberState.AgreementStatus.ACCEPTED,
        ),
    )
    return ms


@pytest.fixture
def appm_cs_user(db):
    g, _ = Group.objects.get_or_create(name="appm_cs")
    u, _ = User.objects.get_or_create(
        username="cmp_test_cs",
        defaults=dict(is_staff=True, is_active=True),
    )
    u.groups.add(g)
    return u


@pytest.fixture
def ms_user(db, ms_ke):
    u, _ = User.objects.get_or_create(
        username="cmp_test_ms",
        defaults=dict(is_active=True, member_state=ms_ke),
    )
    if u.member_state != ms_ke:
        u.member_state = ms_ke
        u.save()
    return u


@pytest.fixture
def product(db):
    cat, _ = ProductCategory.objects.get_or_create(
        name="CmpTestCat",
        defaults=dict(description="Test"),
    )
    prod, _ = Product.objects.get_or_create(
        name="CmpTestProduct",
        defaults=dict(
            category=cat, unit_of_measure="Tablet",
            status=Product.Status.ACTIVE,
        ),
    )
    return prod


@pytest.fixture
def confirmed_order(db, ms_ke, product, appm_cs_user):
    inq = Inquiry.objects.create(
        member_state=ms_ke, submitted_by=appm_cs_user,
        title="Cmp Test Inquiry", description="Test",
        expected_delivery_date=date(2026, 6, 30), status="ACCEPTED",
    )
    InquiryLineItem.objects.create(
        inquiry=inq, product=product, quantity_requested=100,
    )
    quo = Quotation.objects.create(
        inquiry=inq, prepared_by=appm_cs_user,
        valid_until=date(2026, 3, 31), status="ACCEPTED",
    )
    QuotationLineItem.objects.create(
        quotation=quo, product=product,
        quantity=100, unit_price=Decimal("1.00"),
    )
    order = Order.objects.create(
        quotation=quo, member_state=ms_ke,
        expected_delivery_date=date(2026, 5, 30),
        delivery_address="Test, Nairobi",
        created_by=appm_cs_user, status="CONFIRMED",
    )
    return order


@pytest.fixture
def open_complaint(db, confirmed_order, ms_ke, ms_user):
    cmp = Complaint.objects.create(
        order=confirmed_order,
        member_state=ms_ke,
        complaint_type=Complaint.ComplaintType.QUALITY,
        priority=Complaint.Priority.MEDIUM,
        title="Test Complaint",
        description="Test complaint description.",
        submitted_by=ms_user,
    )
    return cmp


@pytest.fixture
def rf():
    return RequestFactory()


# ── Auto-ID ───────────────────────────────────────────────────────

@pytest.mark.django_db
def test_complaint_auto_id(open_complaint):
    assert open_complaint.complaint_id.startswith("CMP-")
    parts = open_complaint.complaint_id.split("-")
    assert len(parts) == 3


@pytest.mark.django_db
def test_complaint_default_status(open_complaint):
    assert open_complaint.status == Complaint.Status.OPEN


# ── FSM: standard path ────────────────────────────────────────────

@pytest.mark.django_db
def test_complaint_investigate(open_complaint, appm_cs_user):
    open_complaint.take_for_investigation(assigned_to=appm_cs_user)
    open_complaint.save()
    cmp = Complaint.objects.get(pk=open_complaint.pk)
    assert cmp.status == Complaint.Status.UNDER_INVESTIGATION
    assert cmp.assigned_to == appm_cs_user


@pytest.mark.django_db
def test_complaint_resolve(open_complaint, appm_cs_user):
    open_complaint.take_for_investigation(assigned_to=appm_cs_user)
    open_complaint.save()
    cmp = Complaint.objects.get(pk=open_complaint.pk)
    cmp.resolve(notes="Issue resolved with supplier.", resolved_by=appm_cs_user)
    cmp.save()
    cmp = Complaint.objects.get(pk=cmp.pk)
    assert cmp.status == Complaint.Status.RESOLVED
    assert cmp.resolution_notes == "Issue resolved with supplier."
    assert cmp.resolved_by == appm_cs_user
    assert cmp.resolved_at is not None


@pytest.mark.django_db
def test_complaint_close_after_resolve(open_complaint, appm_cs_user):
    open_complaint.take_for_investigation(assigned_to=appm_cs_user)
    open_complaint.save()
    cmp = Complaint.objects.get(pk=open_complaint.pk)
    cmp.resolve(notes="Resolved.", resolved_by=appm_cs_user)
    cmp.save()
    cmp = Complaint.objects.get(pk=cmp.pk)
    cmp.close()
    cmp.save()
    cmp = Complaint.objects.get(pk=cmp.pk)
    assert cmp.status == Complaint.Status.CLOSED


# ── FSM: escalation path ──────────────────────────────────────────

@pytest.mark.django_db
def test_complaint_escalate_from_open(open_complaint):
    open_complaint.escalate()
    open_complaint.save()
    cmp = Complaint.objects.get(pk=open_complaint.pk)
    assert cmp.status == Complaint.Status.ESCALATED


@pytest.mark.django_db
def test_complaint_resolve_from_escalated(open_complaint, appm_cs_user):
    open_complaint.escalate()
    open_complaint.save()
    cmp = Complaint.objects.get(pk=open_complaint.pk)
    cmp.resolve(notes="Escalated and resolved.", resolved_by=appm_cs_user)
    cmp.save()
    cmp = Complaint.objects.get(pk=cmp.pk)
    assert cmp.status == Complaint.Status.RESOLVED


# ── FSM guards ────────────────────────────────────────────────────

@pytest.mark.django_db
def test_complaint_cannot_resolve_from_open(open_complaint, appm_cs_user):
    with pytest.raises(TransitionNotAllowed):
        open_complaint.resolve(notes="Direct resolve", resolved_by=appm_cs_user)


@pytest.mark.django_db
def test_complaint_cannot_close_from_open(open_complaint):
    with pytest.raises(TransitionNotAllowed):
        open_complaint.close()


# ── CaseNote immutability ─────────────────────────────────────────

@pytest.mark.django_db
def test_case_note_immutable_on_update(open_complaint, ms_user):
    note = CaseNote.objects.create(
        complaint=open_complaint,
        author=ms_user,
        note="Initial note.",
    )
    note.note = "Modified note."
    with pytest.raises(PermissionError):
        note.save()


@pytest.mark.django_db
def test_case_note_immutable_on_delete(open_complaint, ms_user):
    note = CaseNote.objects.create(
        complaint=open_complaint,
        author=ms_user,
        note="Cannot delete this.",
    )
    with pytest.raises(PermissionError):
        note.delete()


# ── Admin actions: APPM back-office ──────────────────────────────

_MSG = type("M", (), {"add": lambda *a: None})()


@pytest.mark.django_db
def test_admin_investigate_action_requires_appm_cs(rf, open_complaint, ms_user):
    request = rf.post("/")
    request.user = ms_user
    request._messages = _MSG
    admin_inst = ComplaintAdmin(Complaint, appm_admin)
    qs = Complaint.objects.filter(pk=open_complaint.pk)
    admin_inst.investigate_action(request, qs)
    open_complaint = Complaint.objects.get(pk=open_complaint.pk)
    assert open_complaint.status == Complaint.Status.OPEN


@pytest.mark.django_db
def test_admin_investigate_action_appm_cs(rf, open_complaint, appm_cs_user):
    request = rf.post("/")
    request.user = appm_cs_user
    request._messages = _MSG
    admin_inst = ComplaintAdmin(Complaint, appm_admin)
    qs = Complaint.objects.filter(pk=open_complaint.pk)
    admin_inst.investigate_action(request, qs)
    cmp = Complaint.objects.get(pk=open_complaint.pk)
    assert cmp.status == Complaint.Status.UNDER_INVESTIGATION


@pytest.mark.django_db
def test_admin_resolve_blocked_without_notes(rf, open_complaint, appm_cs_user):
    """BR-WF011-05: resolve blocked without resolution_notes."""
    open_complaint.take_for_investigation(assigned_to=appm_cs_user)
    open_complaint.save()
    request = rf.post("/")
    request.user = appm_cs_user
    request._messages = _MSG
    admin_inst = ComplaintAdmin(Complaint, appm_admin)
    qs = Complaint.objects.filter(pk=open_complaint.pk)
    # No resolution_notes set — should be blocked
    admin_inst.resolve_action(request, qs)
    cmp = Complaint.objects.get(pk=open_complaint.pk)
    assert cmp.status == Complaint.Status.UNDER_INVESTIGATION


@pytest.mark.django_db
def test_admin_resolve_with_notes(rf, open_complaint, appm_cs_user):
    open_complaint.take_for_investigation(assigned_to=appm_cs_user)
    open_complaint.save()
    cmp = Complaint.objects.get(pk=open_complaint.pk)
    cmp.resolution_notes = "Issue resolved with supplier credit note."
    cmp.save()
    request = rf.post("/")
    request.user = appm_cs_user
    request._messages = _MSG
    admin_inst = ComplaintAdmin(Complaint, appm_admin)
    qs = Complaint.objects.filter(pk=open_complaint.pk)
    admin_inst.resolve_action(request, qs)
    cmp = Complaint.objects.get(pk=open_complaint.pk)
    assert cmp.status == Complaint.Status.RESOLVED


@pytest.mark.django_db
def test_admin_close_action(rf, open_complaint, appm_cs_user):
    open_complaint.take_for_investigation(assigned_to=appm_cs_user)
    open_complaint.save()
    request = rf.post("/")
    request.user = appm_cs_user
    request._messages = _MSG
    admin_inst = ComplaintAdmin(Complaint, appm_admin)
    qs = Complaint.objects.filter(pk=open_complaint.pk)
    admin_inst.close_action(request, qs)
    cmp = Complaint.objects.get(pk=open_complaint.pk)
    assert cmp.status == Complaint.Status.CLOSED


# ── MS portal ────────────────────────────────────────────────────

@pytest.mark.django_db
def test_ms_portal_complaint_scoped(rf, open_complaint, ms_user):
    request = rf.get("/")
    request.user = ms_user
    admin_inst = ComplaintMSAdmin(Complaint, ms_portal)
    qs = admin_inst.get_queryset(request)
    assert open_complaint in qs


@pytest.mark.django_db
def test_ms_portal_complaint_no_change_after_investigation(
    rf, open_complaint, appm_cs_user, ms_user
):
    open_complaint.take_for_investigation(assigned_to=appm_cs_user)
    open_complaint.save()
    cmp = Complaint.objects.get(pk=open_complaint.pk)
    request = rf.get("/")
    request.user = ms_user
    admin_inst = ComplaintMSAdmin(Complaint, ms_portal)
    assert not admin_inst.has_change_permission(request, cmp)


@pytest.mark.django_db
def test_ms_portal_complaint_no_delete(rf, open_complaint, ms_user):
    request = rf.get("/")
    request.user = ms_user
    admin_inst = ComplaintMSAdmin(Complaint, ms_portal)
    assert not admin_inst.has_delete_permission(request, open_complaint)
