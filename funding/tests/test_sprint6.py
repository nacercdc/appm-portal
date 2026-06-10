"""
funding/tests/test_sprint6.py
------------------------------
Sprint 6 — M04 Funding Visibility tests.

Coverage targets:
  - FundingSource auto-ID, available_balance, committed_amount properties
  - FundingAllocation clean(): BR-WF004-01 (over-commit) and BR-WF004-03 (positive amount)
  - APPM admin: FundingSource and FundingAllocation admin scoping
  - MS portal: read-only, scoped to own member-state orders
"""
import pytest
from datetime import date
from decimal import Decimal
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.test import RequestFactory

from members.models import MemberState, User
from catalogue.models import ProductCategory, Product
from inquiries.models import Inquiry, InquiryLineItem
from quotations.models import Quotation, QuotationLineItem
from orders.models import Order
from funding.models import FundingSource, FundingAllocation
from funding.admin import FundingSourceAdmin, FundingAllocationMSAdmin
from appm.admin_sites import appm_admin, ms_portal


# ── Fixtures ─────────────────────────────────────────────────────

@pytest.fixture
def ms_ke(db):
    ms, _ = MemberState.objects.get_or_create(
        name="FndTestKenya",
        defaults=dict(country="Kenya", region="East Africa", base_currency="USD",
                      status="ACTIVE",
                      agreement_status=MemberState.AgreementStatus.ACCEPTED),
    )
    return ms


@pytest.fixture
def appm_finance_user(db):
    g, _ = Group.objects.get_or_create(name="appm_finance")
    u, _ = User.objects.get_or_create(
        username="fnd_test_finance",
        defaults=dict(is_staff=True, is_active=True, is_appm_staff=True),
    )
    u.groups.add(g)
    return u


@pytest.fixture
def ms_user(db, ms_ke):
    u, _ = User.objects.get_or_create(
        username="fnd_test_ms",
        defaults=dict(is_active=True, member_state=ms_ke),
    )
    return u


@pytest.fixture
def product(db):
    cat, _ = ProductCategory.objects.get_or_create(
        name="FndTestCat", defaults=dict(description="Test"))
    prod, _ = Product.objects.get_or_create(
        name="FndTestProduct",
        defaults=dict(category=cat, unit_of_measure="Vial",
                      status=Product.Status.ACTIVE),
    )
    return prod


@pytest.fixture
def confirmed_order(db, ms_ke, product, appm_finance_user):
    inq = Inquiry.objects.create(
        member_state=ms_ke, submitted_by=appm_finance_user,
        title="Fnd Test Inquiry", description="Test",
        expected_delivery_date=date(2026, 6, 30), status="ACCEPTED",
    )
    InquiryLineItem.objects.create(inquiry=inq, product=product, quantity_requested=100)
    quo = Quotation.objects.create(
        inquiry=inq, prepared_by=appm_finance_user,
        valid_until=date(2026, 3, 31), status="ACCEPTED",
    )
    QuotationLineItem.objects.create(
        quotation=quo, product=product, quantity=100, unit_price=Decimal("1.00"))
    order = Order.objects.create(
        quotation=quo, member_state=ms_ke,
        expected_delivery_date=date(2026, 5, 30),
        delivery_address="Test, Nairobi",
        created_by=appm_finance_user, status="CONFIRMED",
    )
    return order


@pytest.fixture
def funding_source(db, appm_finance_user):
    return FundingSource.objects.create(
        name="WHO Grant 2026",
        donor="World Health Organization",
        fund_type=FundingSource.FundType.GRANT,
        currency="USD",
        total_amount=Decimal("500000.00"),
        created_by=appm_finance_user,
    )


@pytest.fixture
def rf():
    return RequestFactory()


# ── FundingSource: auto-ID ────────────────────────────────────────

@pytest.mark.django_db
def test_funding_source_auto_id(funding_source):
    assert funding_source.fund_id.startswith("FND-")
    parts = funding_source.fund_id.split("-")
    assert len(parts) == 3


@pytest.mark.django_db
def test_funding_source_default_status(funding_source):
    assert funding_source.status == FundingSource.Status.ACTIVE


# ── FundingSource: balance properties ────────────────────────────

@pytest.mark.django_db
def test_funding_source_no_allocations(funding_source):
    assert funding_source.committed_amount == Decimal("0")
    assert funding_source.available_balance == Decimal("500000.00")


@pytest.mark.django_db
def test_funding_source_available_balance_after_allocation(
    funding_source, confirmed_order, appm_finance_user
):
    FundingAllocation.objects.create(
        funding_source=funding_source,
        order=confirmed_order,
        committed_amount=Decimal("150000.00"),
        allocated_by=appm_finance_user,
    )
    assert funding_source.committed_amount == Decimal("150000.00")
    assert funding_source.available_balance == Decimal("350000.00")


# ── FundingAllocation: validation ────────────────────────────────

@pytest.mark.django_db
def test_allocation_zero_amount_raises(funding_source, confirmed_order, appm_finance_user):
    """BR-WF004-03: committed_amount must be > 0."""
    alloc = FundingAllocation(
        funding_source=funding_source,
        order=confirmed_order,
        committed_amount=Decimal("0"),
        allocated_by=appm_finance_user,
    )
    with pytest.raises(ValidationError) as exc_info:
        alloc.clean()
    assert "BR-WF004-03" in str(exc_info.value)


@pytest.mark.django_db
def test_allocation_over_commit_raises(funding_source, confirmed_order, appm_finance_user):
    """BR-WF004-01: cannot exceed source total_amount."""
    alloc = FundingAllocation(
        funding_source=funding_source,
        order=confirmed_order,
        committed_amount=Decimal("600000.00"),  # exceeds 500000
        allocated_by=appm_finance_user,
    )
    with pytest.raises(ValidationError) as exc_info:
        alloc.clean()
    assert "BR-WF004-01" in str(exc_info.value)


@pytest.mark.django_db
def test_allocation_valid_amount(funding_source, confirmed_order, appm_finance_user):
    alloc = FundingAllocation(
        funding_source=funding_source,
        order=confirmed_order,
        committed_amount=Decimal("100000.00"),
        allocated_by=appm_finance_user,
    )
    alloc.clean()  # no error


# ── MS portal: scoped read-only ───────────────────────────────────

@pytest.mark.django_db
def test_ms_portal_allocation_scoped(
    rf, funding_source, confirmed_order, appm_finance_user, ms_user
):
    FundingAllocation.objects.create(
        funding_source=funding_source,
        order=confirmed_order,
        committed_amount=Decimal("50000.00"),
        allocated_by=appm_finance_user,
    )
    request = rf.get("/")
    request.user = ms_user
    admin_inst = FundingAllocationMSAdmin(FundingAllocation, ms_portal)
    qs = admin_inst.get_queryset(request)
    assert qs.count() == 1


@pytest.mark.django_db
def test_ms_portal_allocation_no_add(rf, ms_user):
    request = rf.get("/")
    request.user = ms_user
    admin_inst = FundingAllocationMSAdmin(FundingAllocation, ms_portal)
    assert not admin_inst.has_add_permission(request)


@pytest.mark.django_db
def test_ms_portal_allocation_no_change(
    rf, funding_source, confirmed_order, appm_finance_user, ms_user
):
    alloc = FundingAllocation.objects.create(
        funding_source=funding_source,
        order=confirmed_order,
        committed_amount=Decimal("50000.00"),
        allocated_by=appm_finance_user,
    )
    request = rf.get("/")
    request.user = ms_user
    admin_inst = FundingAllocationMSAdmin(FundingAllocation, ms_portal)
    assert not admin_inst.has_change_permission(request, alloc)
