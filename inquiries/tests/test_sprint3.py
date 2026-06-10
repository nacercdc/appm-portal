"""
inquiries/tests/test_sprint3.py
--------------------------------
Sprint 3 — M05 Inquiry Management tests.

Coverage targets:
  - Inquiry auto-ID generation
  - FSM all valid transitions
  - FSM guards (invalid transitions raise)
  - InquiryLineItem auto line_number, UoM default
  - unique_together (inquiry + product)
  - Business rule: agreement gate (BR-WF005-03)
  - Business rule: line item required before submit (BR-WF005-02)
  - APPM admin actions: take_for_review, accept, reject
  - MS portal: queryset scoped to own MS, submit action, cancel action
  - MS portal: read-only after submission
"""
import pytest
from datetime import date
from django.contrib.admin.sites import AdminSite
from django.contrib.auth.models import Group
from django.test import RequestFactory

from members.models import MemberState, User
from catalogue.models import ProductCategory, Product
from inquiries.models import Inquiry, InquiryLineItem
from inquiries.admin import InquiryAdmin, InquiryMSAdmin
from appm.admin_sites import appm_admin, ms_portal


# ── Fixtures ─────────────────────────────────────────────────────

@pytest.fixture
def ms_ke(db):
    ms, _ = MemberState.objects.get_or_create(
        name="TestKenya",
        defaults=dict(
            country="Kenya", region="East Africa", base_currency="USD",
            status="ACTIVE",
            agreement_status=MemberState.AgreementStatus.ACCEPTED,
        ),
    )
    return ms

@pytest.fixture
def ms_ng(db):
    ms, _ = MemberState.objects.get_or_create(
        name="TestNigeria",
        defaults=dict(
            country="Nigeria", region="West Africa", base_currency="USD",
            status="ACTIVE",
            agreement_status=MemberState.AgreementStatus.ACCEPTED,
        ),
    )
    return ms

@pytest.fixture
def group_ms_proc(db):
    g, _ = Group.objects.get_or_create(name="ms_procurement")
    return g

@pytest.fixture
def group_appm_cs(db):
    g, _ = Group.objects.get_or_create(name="appm_cs")
    return g

@pytest.fixture
def ke_proc(db, ms_ke, group_ms_proc):
    u, created = User.objects.get_or_create(
        username="t_ke_proc",
        defaults=dict(member_state=ms_ke, is_active=True,
                      email="t_ke_proc@test.local"),
    )
    if created:
        u.set_password("test")
        u.save()
    u.groups.add(group_ms_proc)
    return u

@pytest.fixture
def appm_cs(db, group_appm_cs):
    u, created = User.objects.get_or_create(
        username="t_appm_cs",
        defaults=dict(is_active=True, is_staff=True,
                      email="t_appm_cs@test.local"),
    )
    if created:
        u.set_password("test")
        u.save()
    u.groups.add(group_appm_cs)
    return u

@pytest.fixture
def category(db):
    cat, _ = ProductCategory.objects.get_or_create(
        name="Test Category",
        defaults=dict(description="Test"),
    )
    return cat

@pytest.fixture
def product_a(db, category, appm_cs):
    p, _ = Product.objects.get_or_create(
        name="Test Product A",
        defaults=dict(
            category=category, unit_of_measure="Tablet",
            created_by=appm_cs,
        ),
    )
    if p.status == Product.Status.DRAFT:
        p.activate()
        p.save()
    else:
        p = Product.objects.get(pk=p.pk)
    return p

@pytest.fixture
def product_b(db, category, appm_cs):
    p, _ = Product.objects.get_or_create(
        name="Test Product B",
        defaults=dict(
            category=category, unit_of_measure="Vial",
            created_by=appm_cs,
        ),
    )
    if p.status == Product.Status.DRAFT:
        p.activate()
        p.save()
    else:
        p = Product.objects.get(pk=p.pk)
    return p

@pytest.fixture
def draft_inquiry(db, ms_ke, ke_proc):
    return Inquiry.objects.create(
        member_state=ms_ke,
        submitted_by=ke_proc,
        title="Test Inquiry",
        expected_delivery_date=date(2026, 6, 30),
    )

@pytest.fixture
def rf():
    return RequestFactory()


# ── Auto ID ──────────────────────────────────────────────────────

class TestInquiryAutoId:
    def test_auto_id_format(self, draft_inquiry):
        assert draft_inquiry.inquiry_id.startswith("INQ-")
        parts = draft_inquiry.inquiry_id.split("-")
        assert len(parts) == 3
        assert parts[0] == "INQ"
        assert parts[2].isdigit()

    def test_two_inquiries_different_ids(self, db, ms_ke, ke_proc):
        i1 = Inquiry.objects.create(
            member_state=ms_ke, submitted_by=ke_proc,
            title="Inq A", expected_delivery_date=date(2026, 6, 30),
        )
        i2 = Inquiry.objects.create(
            member_state=ms_ke, submitted_by=ke_proc,
            title="Inq B", expected_delivery_date=date(2026, 6, 30),
        )
        assert i1.inquiry_id != i2.inquiry_id

    def test_str_representation(self, draft_inquiry):
        assert draft_inquiry.inquiry_id in str(draft_inquiry)
        assert "DRAFT" in str(draft_inquiry)


# ── FSM transitions ───────────────────────────────────────────────

class TestInquiryFSM:
    def test_submit(self, draft_inquiry):
        draft_inquiry.submit()
        draft_inquiry.save()
        inq = Inquiry.objects.get(pk=draft_inquiry.pk)
        assert inq.status == Inquiry.Status.SUBMITTED
        assert inq.submitted_at is not None

    def test_take_for_review(self, draft_inquiry, appm_cs):
        draft_inquiry.submit()
        draft_inquiry.save()
        draft_inquiry = Inquiry.objects.get(pk=draft_inquiry.pk)
        draft_inquiry.take_for_review(reviewed_by=appm_cs)
        draft_inquiry.save()
        inq = Inquiry.objects.get(pk=draft_inquiry.pk)
        assert inq.status == Inquiry.Status.UNDER_REVIEW
        assert inq.reviewed_by == appm_cs
        assert inq.reviewed_at is not None

    def test_accept(self, draft_inquiry, appm_cs):
        draft_inquiry.submit()
        draft_inquiry.save()
        draft_inquiry = Inquiry.objects.get(pk=draft_inquiry.pk)
        draft_inquiry.take_for_review(reviewed_by=appm_cs)
        draft_inquiry.save()
        draft_inquiry = Inquiry.objects.get(pk=draft_inquiry.pk)
        draft_inquiry.accept()
        draft_inquiry.save()
        inq = Inquiry.objects.get(pk=draft_inquiry.pk)
        assert inq.status == Inquiry.Status.ACCEPTED

    def test_reject(self, draft_inquiry, appm_cs):
        draft_inquiry.submit()
        draft_inquiry.save()
        draft_inquiry = Inquiry.objects.get(pk=draft_inquiry.pk)
        draft_inquiry.take_for_review(reviewed_by=appm_cs)
        draft_inquiry.save()
        draft_inquiry = Inquiry.objects.get(pk=draft_inquiry.pk)
        draft_inquiry.reject(reason="Insufficient programme justification.")
        draft_inquiry.save()
        inq = Inquiry.objects.get(pk=draft_inquiry.pk)
        assert inq.status == Inquiry.Status.REJECTED
        assert "Insufficient" in inq.rejection_reason

    def test_cancel_from_draft(self, draft_inquiry):
        draft_inquiry.cancel()
        draft_inquiry.save()
        inq = Inquiry.objects.get(pk=draft_inquiry.pk)
        assert inq.status == Inquiry.Status.CANCELLED

    def test_cancel_from_submitted(self, draft_inquiry):
        draft_inquiry.submit()
        draft_inquiry.save()
        draft_inquiry = Inquiry.objects.get(pk=draft_inquiry.pk)
        draft_inquiry.cancel()
        draft_inquiry.save()
        inq = Inquiry.objects.get(pk=draft_inquiry.pk)
        assert inq.status == Inquiry.Status.CANCELLED

    def test_invalid_transition_draft_to_accepted(self, draft_inquiry):
        from django_fsm import TransitionNotAllowed
        with pytest.raises((TransitionNotAllowed, AttributeError, Exception)):
            draft_inquiry.accept()

    def test_invalid_direct_assignment(self, draft_inquiry):
        with pytest.raises(AttributeError):
            draft_inquiry.status = Inquiry.Status.ACCEPTED


# ── InquiryLineItem ───────────────────────────────────────────────

class TestInquiryLineItem:
    def test_auto_line_number(self, draft_inquiry, product_a, product_b):
        l1 = InquiryLineItem.objects.create(
            inquiry=draft_inquiry, product=product_a, quantity_requested=100,
        )
        l2 = InquiryLineItem.objects.create(
            inquiry=draft_inquiry, product=product_b, quantity_requested=200,
        )
        assert l1.line_number == 1
        assert l2.line_number == 2

    def test_uom_defaults_from_product(self, draft_inquiry, product_a):
        line = InquiryLineItem.objects.create(
            inquiry=draft_inquiry, product=product_a, quantity_requested=100,
        )
        assert line.unit_of_measure == "Tablet"

    def test_uom_override(self, draft_inquiry, product_a):
        line = InquiryLineItem.objects.create(
            inquiry=draft_inquiry, product=product_a,
            quantity_requested=100, unit_of_measure="Box",
        )
        assert line.unit_of_measure == "Box"

    def test_unique_product_per_inquiry(self, draft_inquiry, product_a):
        InquiryLineItem.objects.create(
            inquiry=draft_inquiry, product=product_a, quantity_requested=100,
        )
        from django.db import IntegrityError
        with pytest.raises(IntegrityError):
            InquiryLineItem.objects.create(
                inquiry=draft_inquiry, product=product_a, quantity_requested=200,
            )

    def test_str_representation(self, draft_inquiry, product_a):
        line = InquiryLineItem.objects.create(
            inquiry=draft_inquiry, product=product_a, quantity_requested=100,
        )
        assert draft_inquiry.inquiry_id in str(line)
        assert product_a.product_id in str(line)


# ── APPM admin actions ───────────────────────────────────────────

class TestInquiryAPPMAdmin:
    def test_take_for_review_action(self, db, draft_inquiry, appm_cs, rf):
        draft_inquiry.submit()
        draft_inquiry.save()
        draft_inquiry = Inquiry.objects.get(pk=draft_inquiry.pk)

        request = rf.post("/")
        request.user = appm_cs
        request._messages = type("M", (), {"add": lambda *a: None})()

        ma = InquiryAdmin(Inquiry, appm_admin)
        ma.take_for_review_action(request, Inquiry.objects.filter(pk=draft_inquiry.pk))

        inq = Inquiry.objects.get(pk=draft_inquiry.pk)
        assert inq.status == Inquiry.Status.UNDER_REVIEW

    def test_accept_action(self, db, draft_inquiry, appm_cs, rf):
        draft_inquiry.submit()
        draft_inquiry.save()
        draft_inquiry = Inquiry.objects.get(pk=draft_inquiry.pk)
        draft_inquiry.take_for_review(reviewed_by=appm_cs)
        draft_inquiry.save()
        draft_inquiry = Inquiry.objects.get(pk=draft_inquiry.pk)

        request = rf.post("/")
        request.user = appm_cs
        request._messages = type("M", (), {"add": lambda *a: None})()

        ma = InquiryAdmin(Inquiry, appm_admin)
        ma.accept_action(request, Inquiry.objects.filter(pk=draft_inquiry.pk))

        inq = Inquiry.objects.get(pk=draft_inquiry.pk)
        assert inq.status == Inquiry.Status.ACCEPTED

    def test_reject_action(self, db, draft_inquiry, appm_cs, rf):
        draft_inquiry.submit()
        draft_inquiry.save()
        draft_inquiry = Inquiry.objects.get(pk=draft_inquiry.pk)
        draft_inquiry.take_for_review(reviewed_by=appm_cs)
        draft_inquiry.save()
        draft_inquiry = Inquiry.objects.get(pk=draft_inquiry.pk)

        request = rf.post("/")
        request.user = appm_cs
        request._messages = type("M", (), {"add": lambda *a: None})()

        ma = InquiryAdmin(Inquiry, appm_admin)
        ma.reject_action(request, Inquiry.objects.filter(pk=draft_inquiry.pk))

        inq = Inquiry.objects.get(pk=draft_inquiry.pk)
        assert inq.status == Inquiry.Status.REJECTED


# ── MS portal ────────────────────────────────────────────────────

class TestInquiryMSPortal:
    def test_queryset_scoped_to_own_ms(self, db, draft_inquiry, ke_proc,
                                       ms_ng, rf):
        # Create an inquiry for Nigeria
        ng_proc, _ = User.objects.get_or_create(
            username="t_ng_proc2",
            defaults=dict(member_state=ms_ng, is_active=True,
                          email="t_ng_proc2@test.local"),
        )
        Inquiry.objects.create(
            member_state=ms_ng, submitted_by=ng_proc,
            title="NG Inquiry", expected_delivery_date=date(2026, 6, 30),
        )
        request = rf.get("/")
        request.user = ke_proc
        ma = InquiryMSAdmin(Inquiry, ms_portal)
        qs = ma.get_queryset(request)
        for inq in qs:
            assert inq.member_state == ke_proc.member_state

    def test_submit_action_no_agreement(self, db, draft_inquiry, ke_proc, ms_ke, rf):
        ms_ke.agreement_status = MemberState.AgreementStatus.PENDING
        ms_ke.save()

        request = rf.post("/")
        request.user = ke_proc
        messages_added = []
        request._messages = type("M", (), {
            "add": lambda self, level, msg, extra: messages_added.append((level, msg))
        })()

        ma = InquiryMSAdmin(Inquiry, ms_portal)
        ma.submit_action(request, Inquiry.objects.filter(pk=draft_inquiry.pk))

        inq = Inquiry.objects.get(pk=draft_inquiry.pk)
        assert inq.status == Inquiry.Status.DRAFT  # not submitted

    def test_submit_action_no_line_items(self, db, draft_inquiry, ke_proc, ms_ke, rf):
        ms_ke.agreement_status = MemberState.AgreementStatus.ACCEPTED
        ms_ke.save()

        request = rf.post("/")
        request.user = ke_proc
        request._messages = type("M", (), {"add": lambda *a: None})()

        ma = InquiryMSAdmin(Inquiry, ms_portal)
        ma.submit_action(request, Inquiry.objects.filter(pk=draft_inquiry.pk))

        inq = Inquiry.objects.get(pk=draft_inquiry.pk)
        assert inq.status == Inquiry.Status.DRAFT  # not submitted — no lines

    def test_submit_action_success(self, db, draft_inquiry, ke_proc, ms_ke,
                                   product_a, rf):
        ms_ke.agreement_status = MemberState.AgreementStatus.ACCEPTED
        ms_ke.save()
        InquiryLineItem.objects.create(
            inquiry=draft_inquiry, product=product_a, quantity_requested=100,
        )

        request = rf.post("/")
        request.user = ke_proc
        request._messages = type("M", (), {"add": lambda *a: None})()

        ma = InquiryMSAdmin(Inquiry, ms_portal)
        ma.submit_action(request, Inquiry.objects.filter(pk=draft_inquiry.pk))

        inq = Inquiry.objects.get(pk=draft_inquiry.pk)
        assert inq.status == Inquiry.Status.SUBMITTED

    def test_cancel_action(self, db, draft_inquiry, ke_proc, rf):
        request = rf.post("/")
        request.user = ke_proc
        request._messages = type("M", (), {"add": lambda *a: None})()

        ma = InquiryMSAdmin(Inquiry, ms_portal)
        ma.cancel_action(request, Inquiry.objects.filter(pk=draft_inquiry.pk))

        inq = Inquiry.objects.get(pk=draft_inquiry.pk)
        assert inq.status == Inquiry.Status.CANCELLED

    def test_has_view_permission(self, db, ke_proc, rf):
        request = rf.get("/")
        request.user = ke_proc
        ma = InquiryMSAdmin(Inquiry, ms_portal)
        assert ma.has_view_permission(request) is True

    def test_no_change_after_submission(self, db, draft_inquiry, ke_proc, rf):
        draft_inquiry.submit()
        draft_inquiry.save()
        draft_inquiry = Inquiry.objects.get(pk=draft_inquiry.pk)

        request = rf.get("/")
        request.user = ke_proc
        ma = InquiryMSAdmin(Inquiry, ms_portal)
        assert ma.has_change_permission(request, draft_inquiry) is False

    def test_no_delete_permission(self, db, draft_inquiry, ke_proc, rf):
        request = rf.get("/")
        request.user = ke_proc
        ma = InquiryMSAdmin(Inquiry, ms_portal)
        assert ma.has_delete_permission(request, draft_inquiry) is False
