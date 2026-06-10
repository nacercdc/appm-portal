"""
quotations/tests/test_sprint3.py
---------------------------------
Sprint 3 — M06 Quotation Management tests.
"""
import pytest
from datetime import date, timedelta
from decimal import Decimal
from django.contrib.auth.models import Group
from django.test import RequestFactory

from members.models import MemberState, User
from catalogue.models import ProductCategory, Product
from inquiries.models import Inquiry, InquiryLineItem
from quotations.models import Quotation, QuotationLineItem
from quotations.admin import QuotationAdmin, QuotationMSAdmin
from appm.admin_sites import appm_admin, ms_portal


# ── Fixtures ─────────────────────────────────────────────────────

@pytest.fixture
def ms_ke(db):
    ms, _ = MemberState.objects.get_or_create(
        name="QTestKenya",
        defaults=dict(
            country="Kenya", region="East Africa", base_currency="USD",
            status="ACTIVE",
            agreement_status=MemberState.AgreementStatus.ACCEPTED,
        ),
    )
    return ms

@pytest.fixture
def group_ms_auth(db):
    g, _ = Group.objects.get_or_create(name="ms_authoriser")
    return g

@pytest.fixture
def group_appm_proc(db):
    g, _ = Group.objects.get_or_create(name="appm_procurement")
    return g

@pytest.fixture
def group_appm_cs(db):
    g, _ = Group.objects.get_or_create(name="appm_cs")
    return g

@pytest.fixture
def ke_proc(db, ms_ke):
    u, created = User.objects.get_or_create(
        username="qt_ke_proc",
        defaults=dict(member_state=ms_ke, is_active=True,
                      email="qt_ke_proc@test.local"),
    )
    if created:
        u.set_password("test")
        u.save()
    return u

@pytest.fixture
def ke_auth(db, ms_ke, group_ms_auth):
    u, created = User.objects.get_or_create(
        username="qt_ke_auth",
        defaults=dict(member_state=ms_ke, is_active=True,
                      email="qt_ke_auth@test.local"),
    )
    if created:
        u.set_password("test")
        u.save()
    u.groups.add(group_ms_auth)
    return u

@pytest.fixture
def appm_proc(db, group_appm_proc):
    u, created = User.objects.get_or_create(
        username="qt_appm_proc",
        defaults=dict(is_active=True, is_staff=True,
                      email="qt_appm_proc@test.local"),
    )
    if created:
        u.set_password("test")
        u.save()
    u.groups.add(group_appm_proc)
    return u

@pytest.fixture
def appm_cs(db, group_appm_cs):
    u, created = User.objects.get_or_create(
        username="qt_appm_cs",
        defaults=dict(is_active=True, is_staff=True,
                      email="qt_appm_cs@test.local"),
    )
    if created:
        u.set_password("test")
        u.save()
    u.groups.add(group_appm_cs)
    return u

@pytest.fixture
def category(db):
    cat, _ = ProductCategory.objects.get_or_create(
        name="QTest Category",
        defaults=dict(description="Quotation test"),
    )
    return cat

@pytest.fixture
def product(db, category, appm_proc):
    p, _ = Product.objects.get_or_create(
        name="QTest Product",
        defaults=dict(
            category=category, unit_of_measure="Tablet",
            created_by=appm_proc,
        ),
    )
    if p.status == Product.Status.DRAFT:
        p.activate()
        p.save()
    else:
        p = Product.objects.get(pk=p.pk)
    return p

@pytest.fixture
def accepted_inquiry(db, ms_ke, ke_proc, product):
    inq = Inquiry.objects.create(
        member_state=ms_ke, submitted_by=ke_proc,
        title="QTest Inquiry", expected_delivery_date=date(2026, 6, 30),
        status="ACCEPTED",
    )
    InquiryLineItem.objects.create(
        inquiry=inq, product=product, quantity_requested=10000,
    )
    return inq

@pytest.fixture
def draft_quotation(db, accepted_inquiry, appm_proc):
    return Quotation.objects.create(
        inquiry=accepted_inquiry,
        prepared_by=appm_proc,
        valid_until=date(2026, 3, 31),
        currency="USD",
        incoterms="CIF",
    )

@pytest.fixture
def rf():
    return RequestFactory()


# ── Auto ID ──────────────────────────────────────────────────────

class TestQuotationAutoId:
    def test_auto_id_format(self, draft_quotation):
        assert draft_quotation.quotation_id.startswith("QUO-")
        parts = draft_quotation.quotation_id.split("-")
        assert len(parts) == 3
        assert parts[2].isdigit()

    def test_two_quotations_different_ids(self, db, accepted_inquiry, appm_proc):
        q1 = Quotation.objects.create(
            inquiry=accepted_inquiry, prepared_by=appm_proc,
            valid_until=date(2026, 3, 31), version=1,
        )
        # second quotation needs different version
        q2 = Quotation.objects.create(
            inquiry=accepted_inquiry, prepared_by=appm_proc,
            valid_until=date(2026, 4, 30), version=2,
        )
        assert q1.quotation_id != q2.quotation_id

    def test_str_representation(self, draft_quotation):
        s = str(draft_quotation)
        assert draft_quotation.quotation_id in s
        assert "DRAFT" in s


# ── FSM transitions ───────────────────────────────────────────────

class TestQuotationFSM:
    def test_issue(self, draft_quotation, appm_cs):
        draft_quotation.issue(issued_by=appm_cs)
        draft_quotation.save()
        quo = Quotation.objects.get(pk=draft_quotation.pk)
        assert quo.status == Quotation.Status.ISSUED
        assert quo.issued_at is not None
        assert quo.issued_by == appm_cs

    def test_accept(self, draft_quotation, appm_cs, ke_auth):
        draft_quotation.issue(issued_by=appm_cs)
        draft_quotation.save()
        draft_quotation = Quotation.objects.get(pk=draft_quotation.pk)
        draft_quotation.accept(responded_by=ke_auth)
        draft_quotation.save()
        quo = Quotation.objects.get(pk=draft_quotation.pk)
        assert quo.status == Quotation.Status.ACCEPTED
        assert quo.responded_by == ke_auth
        assert quo.responded_at is not None

    def test_decline(self, draft_quotation, appm_cs, ke_auth):
        draft_quotation.issue(issued_by=appm_cs)
        draft_quotation.save()
        draft_quotation = Quotation.objects.get(pk=draft_quotation.pk)
        draft_quotation.decline(reason="Price too high.", responded_by=ke_auth)
        draft_quotation.save()
        quo = Quotation.objects.get(pk=draft_quotation.pk)
        assert quo.status == Quotation.Status.DECLINED
        assert "Price too high" in quo.decline_reason

    def test_expire(self, draft_quotation, appm_cs):
        draft_quotation.issue(issued_by=appm_cs)
        draft_quotation.save()
        draft_quotation = Quotation.objects.get(pk=draft_quotation.pk)
        draft_quotation.expire()
        draft_quotation.save()
        quo = Quotation.objects.get(pk=draft_quotation.pk)
        assert quo.status == Quotation.Status.EXPIRED

    def test_supersede(self, draft_quotation):
        draft_quotation.supersede()
        draft_quotation.save()
        quo = Quotation.objects.get(pk=draft_quotation.pk)
        assert quo.status == Quotation.Status.SUPERSEDED

    def test_invalid_accept_from_draft(self, draft_quotation):
        from django_fsm import TransitionNotAllowed
        with pytest.raises((TransitionNotAllowed, Exception)):
            draft_quotation.accept()

    def test_invalid_direct_status_assignment(self, draft_quotation):
        with pytest.raises(AttributeError):
            draft_quotation.status = Quotation.Status.ACCEPTED

    def test_unique_inquiry_version(self, db, accepted_inquiry, appm_proc):
        Quotation.objects.create(
            inquiry=accepted_inquiry, prepared_by=appm_proc,
            valid_until=date(2026, 3, 31), version=1,
        )
        from django.db import IntegrityError
        with pytest.raises(IntegrityError):
            Quotation.objects.create(
                inquiry=accepted_inquiry, prepared_by=appm_proc,
                valid_until=date(2026, 4, 30), version=1,
            )


# ── QuotationLineItem ─────────────────────────────────────────────

class TestQuotationLineItem:
    def test_total_price_computed(self, draft_quotation, product):
        line = QuotationLineItem.objects.create(
            quotation=draft_quotation, product=product,
            quantity=1000, unit_price=Decimal("0.0420"),
        )
        assert line.total_price == Decimal("42.00")

    def test_quotation_total_recomputed(self, draft_quotation, product, accepted_inquiry, appm_proc, category):
        p2, _ = Product.objects.get_or_create(
            name="QTest Product 2",
            defaults=dict(category=category, unit_of_measure="Vial", created_by=appm_proc),
        )
        if p2.status == Product.Status.DRAFT:
            p2.activate()
            p2.save()
        else:
            p2 = Product.objects.get(pk=p2.pk)

        QuotationLineItem.objects.create(
            quotation=draft_quotation, product=product,
            quantity=1000, unit_price=Decimal("0.0420"),
        )
        QuotationLineItem.objects.create(
            quotation=draft_quotation, product=p2,
            quantity=500, unit_price=Decimal("0.10"),
        )
        quo = Quotation.objects.get(pk=draft_quotation.pk)
        assert quo.total_amount == Decimal("42.00") + Decimal("50.00")

    def test_uom_defaults_from_product(self, draft_quotation, product):
        line = QuotationLineItem.objects.create(
            quotation=draft_quotation, product=product,
            quantity=100, unit_price=Decimal("1.00"),
        )
        assert line.unit_of_measure == "Tablet"

    def test_auto_line_number(self, draft_quotation, product, category, appm_proc):
        p2, _ = Product.objects.get_or_create(
            name="QTest LineNum",
            defaults=dict(category=category, unit_of_measure="Box", created_by=appm_proc),
        )
        if p2.status == Product.Status.DRAFT:
            p2.activate()
            p2.save()
        else:
            p2 = Product.objects.get(pk=p2.pk)
        l1 = QuotationLineItem.objects.create(
            quotation=draft_quotation, product=product,
            quantity=100, unit_price=Decimal("1.00"),
        )
        l2 = QuotationLineItem.objects.create(
            quotation=draft_quotation, product=p2,
            quantity=200, unit_price=Decimal("2.00"),
        )
        assert l1.line_number == 1
        assert l2.line_number == 2

    def test_str_representation(self, draft_quotation, product):
        line = QuotationLineItem.objects.create(
            quotation=draft_quotation, product=product,
            quantity=100, unit_price=Decimal("1.00"),
        )
        assert draft_quotation.quotation_id in str(line)
        assert product.product_id in str(line)

    def test_pricing_not_on_product(self):
        """BR-WF003-02: Product model must have no pricing fields."""
        product_fields = [f.name for f in Product._meta.get_fields()]
        for price_field in ["unit_price", "price", "cost", "rate"]:
            assert price_field not in product_fields


# ── APPM admin actions ────────────────────────────────────────────

class TestQuotationAPPMAdmin:
    def test_issue_action(self, db, draft_quotation, product, appm_cs, rf):
        QuotationLineItem.objects.create(
            quotation=draft_quotation, product=product,
            quantity=1000, unit_price=Decimal("0.05"),
        )
        request = rf.post("/")
        request.user = appm_cs
        request._messages = type("M", (), {"add": lambda *a: None})()

        ma = QuotationAdmin(Quotation, appm_admin)
        ma.issue_action(request, Quotation.objects.filter(pk=draft_quotation.pk))

        quo = Quotation.objects.get(pk=draft_quotation.pk)
        assert quo.status == Quotation.Status.ISSUED

    def test_issue_action_no_lines_rejected(self, db, draft_quotation, appm_cs, rf):
        request = rf.post("/")
        request.user = appm_cs
        request._messages = type("M", (), {"add": lambda *a: None})()

        ma = QuotationAdmin(Quotation, appm_admin)
        ma.issue_action(request, Quotation.objects.filter(pk=draft_quotation.pk))

        quo = Quotation.objects.get(pk=draft_quotation.pk)
        assert quo.status == Quotation.Status.DRAFT  # unchanged


# ── MS portal ────────────────────────────────────────────────────

class TestQuotationMSPortal:
    def _make_issued_quotation(self, draft_quotation, product, appm_cs):
        QuotationLineItem.objects.create(
            quotation=draft_quotation, product=product,
            quantity=1000, unit_price=Decimal("0.05"),
        )
        draft_quotation.issue(issued_by=appm_cs)
        draft_quotation.save()
        return Quotation.objects.get(pk=draft_quotation.pk)

    def test_accept_action_authoriser_only(self, db, draft_quotation, product,
                                           appm_cs, ke_proc, rf):
        quo = self._make_issued_quotation(draft_quotation, product, appm_cs)

        request = rf.post("/")
        request.user = ke_proc  # not an authoriser
        request._messages = type("M", (), {"add": lambda *a: None})()

        ma = QuotationMSAdmin(Quotation, ms_portal)
        ma.accept_action(request, Quotation.objects.filter(pk=quo.pk))

        quo = Quotation.objects.get(pk=quo.pk)
        assert quo.status == Quotation.Status.ISSUED  # not accepted

    def test_accept_action_by_authoriser(self, db, draft_quotation, product,
                                          appm_cs, ke_auth, rf):
        quo = self._make_issued_quotation(draft_quotation, product, appm_cs)

        request = rf.post("/")
        request.user = ke_auth
        request._messages = type("M", (), {"add": lambda *a: None})()

        ma = QuotationMSAdmin(Quotation, ms_portal)
        ma.accept_action(request, Quotation.objects.filter(pk=quo.pk))

        quo = Quotation.objects.get(pk=quo.pk)
        assert quo.status == Quotation.Status.ACCEPTED

    def test_decline_action_by_authoriser(self, db, draft_quotation, product,
                                           appm_cs, ke_auth, rf):
        quo = self._make_issued_quotation(draft_quotation, product, appm_cs)

        request = rf.post("/")
        request.user = ke_auth
        request._messages = type("M", (), {"add": lambda *a: None})()

        ma = QuotationMSAdmin(Quotation, ms_portal)
        ma.decline_action(request, Quotation.objects.filter(pk=quo.pk))

        quo = Quotation.objects.get(pk=quo.pk)
        assert quo.status == Quotation.Status.DECLINED

    def test_queryset_own_ms_only(self, db, draft_quotation, product,
                                   appm_cs, ke_auth, rf):
        quo = self._make_issued_quotation(draft_quotation, product, appm_cs)

        request = rf.get("/")
        request.user = ke_auth
        ma = QuotationMSAdmin(Quotation, ms_portal)
        qs = ma.get_queryset(request)
        for q in qs:
            assert q.inquiry.member_state == ke_auth.member_state

    def test_no_add_permission(self, db, ke_auth, rf):
        request = rf.get("/")
        request.user = ke_auth
        ma = QuotationMSAdmin(Quotation, ms_portal)
        assert ma.has_add_permission(request) is False

    def test_no_change_permission(self, db, draft_quotation, ke_auth, rf):
        request = rf.get("/")
        request.user = ke_auth
        ma = QuotationMSAdmin(Quotation, ms_portal)
        assert ma.has_change_permission(request, draft_quotation) is False

    def test_has_view_permission(self, db, ke_auth, rf):
        request = rf.get("/")
        request.user = ke_auth
        ma = QuotationMSAdmin(Quotation, ms_portal)
        assert ma.has_view_permission(request) is True
