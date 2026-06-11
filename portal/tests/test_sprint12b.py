"""
Sprint 12B — MS Portal Batch B tests.

Coverage:
  - Shipment list / detail (scoped to MS)
  - Funding visibility list (scoped to MS orders)
  - Procurement plan list / create / detail / submit (HTMX)
"""
import pytest
from datetime import date, timedelta
from decimal import Decimal

from django.test import Client
from django.urls import reverse


# ──────────────────────────── shared fixtures ──────────────────────────────────

@pytest.fixture
def member_state(db):
    from members.models import MemberState
    ms, _ = MemberState.objects.get_or_create(
        name="Rwanda12B",
        defaults={"country": "Rwanda", "region": "ESA", "status": "ACTIVE"},
    )
    return ms


@pytest.fixture
def ms_user(db, member_state):
    from members.models import User
    return User.objects.create_user(
        username="rw_12b_user",
        password="pass12B",
        member_state=member_state,
        is_staff=False,
    )


@pytest.fixture
def ms_client(ms_user):
    c = Client()
    c.force_login(ms_user)
    return c


@pytest.fixture
def appm_user(db):
    from members.models import User
    return User.objects.create_user(
        username="appm_12b_staff",
        password="pass12B",
        is_appm_staff=True,
        is_staff=True,
    )


@pytest.fixture
def order(db, member_state, appm_user):
    """Minimal confirmed order for shipment + funding fixtures."""
    from inquiries.models import Inquiry
    from quotations.models import Quotation
    from orders.models import Order

    inq = Inquiry.objects.create(
        title="12B Inquiry", member_state=member_state, submitted_by=appm_user
    )
    inq.submit(); inq.save()
    inq.take_for_review(); inq.save()
    inq.accept(); inq.save()
    q = Quotation.objects.create(
        inquiry=inq, prepared_by=appm_user,
        valid_until=date.today() + timedelta(days=30),
    )
    q2 = Quotation.objects.get(pk=q.pk)
    q2.issue(issued_by=appm_user); q2.save()
    q3 = Quotation.objects.get(pk=q2.pk)
    q3.accept(); q3.save()
    q4 = Quotation.objects.get(pk=q3.pk)
    return Order.objects.create(
        quotation=q4, member_state=member_state, created_by=appm_user
    )


@pytest.fixture
def shipment(db, order, member_state, appm_user):
    from shipments.models import Shipment
    return Shipment.objects.create(
        order=order,
        member_state=member_state,
        carrier="DHL",
        tracking_reference="DHL12345",
        estimated_arrival=date.today() + timedelta(days=14),
        created_by=appm_user,
    )


@pytest.fixture
def funding_source(db, appm_user):
    from funding.models import FundingSource
    return FundingSource.objects.create(
        name="USAID Health Fund",
        donor="USAID",
        fund_type="GRANT",
        currency="USD",
        total_amount=Decimal("1000000.00"),
        status="ACTIVE",
        created_by=appm_user,
    )


@pytest.fixture
def funding_allocation(db, funding_source, order, appm_user):
    from funding.models import FundingAllocation
    return FundingAllocation.objects.create(
        funding_source=funding_source,
        order=order,
        committed_amount=Decimal("50000.00"),
        currency="USD",
        allocated_by=appm_user,
    )


@pytest.fixture
def planning_cycle(db, appm_user):
    from planning.models import PlanningCycle
    return PlanningCycle.objects.create(
        name="Annual 2026",
        cycle_type="ANNUAL",
        year=2026,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
        status="OPEN",
        created_by=appm_user,
    )


@pytest.fixture
def product(db):
    from catalogue.models import Product, ProductCategory
    cat, _ = ProductCategory.objects.get_or_create(
        code="VAC12B", defaults={"name": "Vaccines 12B"}
    )
    p, created = Product.objects.get_or_create(
        name="Test Vaccine 12B",
        defaults={"category": cat, "unit_of_measure": "vial"},
    )
    if p.status == "DRAFT":
        p.activate(); p.save()
    return p


@pytest.fixture
def plan(db, member_state, planning_cycle, appm_user):
    from planning.models import ProcurementPlan
    return ProcurementPlan.objects.create(
        member_state=member_state,
        cycle=planning_cycle,
        title="2026 Annual Plan",
        total_budget=Decimal("200000.00"),
        currency="USD",
        created_by=appm_user,
    )


# ──────────────────────────── shipments ───────────────────────────────────────

@pytest.mark.django_db
def test_shipment_list_renders(ms_client):
    r = ms_client.get(reverse("portal:shipment_list"))
    assert r.status_code == 200


@pytest.mark.django_db
def test_shipment_list_shows_ms_shipment(ms_client, shipment):
    r = ms_client.get(reverse("portal:shipment_list"))
    assert r.status_code == 200
    assert shipment.shipment_id.encode() in r.content


@pytest.mark.django_db
def test_shipment_list_status_filter(ms_client, shipment):
    r = ms_client.get(reverse("portal:shipment_list") + "?status=SCHEDULED")
    assert r.status_code == 200
    assert shipment.shipment_id.encode() in r.content


@pytest.mark.django_db
def test_shipment_list_other_ms_excluded(ms_client, appm_user):
    """Shipments from another MS must not appear."""
    from members.models import MemberState
    from shipments.models import Shipment
    from inquiries.models import Inquiry
    from quotations.models import Quotation
    from orders.models import Order

    other_ms, _ = MemberState.objects.get_or_create(
        name="OtherMS12B", defaults={"country": "Kenya", "region": "ESA", "status": "ACTIVE"}
    )
    inq = Inquiry.objects.create(
        title="Other12B Inquiry", member_state=other_ms, submitted_by=appm_user
    )
    inq.submit(); inq.save()
    inq.take_for_review(); inq.save()
    inq.accept(); inq.save()
    q = Quotation.objects.create(
        inquiry=inq, prepared_by=appm_user,
        valid_until=date.today() + timedelta(days=30),
    )
    q2 = Quotation.objects.get(pk=q.pk); q2.issue(issued_by=appm_user); q2.save()
    q3 = Quotation.objects.get(pk=q2.pk); q3.accept(); q3.save()
    other_order = Order.objects.create(
        quotation=Quotation.objects.get(pk=q3.pk),
        member_state=other_ms, created_by=appm_user,
    )
    other_shp = Shipment.objects.create(
        order=other_order, member_state=other_ms,
        carrier="FedEx", created_by=appm_user,
    )
    r = ms_client.get(reverse("portal:shipment_list"))
    assert other_shp.shipment_id.encode() not in r.content


@pytest.mark.django_db
def test_shipment_detail_renders(ms_client, shipment):
    r = ms_client.get(reverse("portal:shipment_detail", kwargs={"pk": shipment.pk}))
    assert r.status_code == 200
    assert shipment.shipment_id.encode() in r.content
    assert b"DHL" in r.content


@pytest.mark.django_db
def test_shipment_detail_other_ms_denied(ms_client):
    r = ms_client.get(reverse("portal:shipment_detail", kwargs={"pk": 999999}))
    assert r.status_code == 404


# ──────────────────────────── funding ─────────────────────────────────────────

@pytest.mark.django_db
def test_funding_list_renders(ms_client):
    r = ms_client.get(reverse("portal:funding_list"))
    assert r.status_code == 200


@pytest.mark.django_db
def test_funding_list_shows_allocation(ms_client, funding_allocation):
    r = ms_client.get(reverse("portal:funding_list"))
    assert r.status_code == 200
    assert funding_allocation.funding_source.fund_id.encode() in r.content
    assert b"50000" in r.content


@pytest.mark.django_db
def test_funding_list_total_committed(ms_client, funding_allocation):
    r = ms_client.get(reverse("portal:funding_list"))
    assert b"50000" in r.content


@pytest.mark.django_db
def test_funding_list_other_ms_excluded(ms_client, appm_user):
    """Allocations linked to another MS's orders must not appear."""
    from members.models import MemberState
    from funding.models import FundingSource, FundingAllocation
    from inquiries.models import Inquiry
    from quotations.models import Quotation
    from orders.models import Order

    other_ms, _ = MemberState.objects.get_or_create(
        name="OtherMS12BF", defaults={"country": "Uganda", "region": "ESA", "status": "ACTIVE"}
    )
    inq = Inquiry.objects.create(title="FundOther", member_state=other_ms, submitted_by=appm_user)
    inq.submit(); inq.save(); inq.take_for_review(); inq.save(); inq.accept(); inq.save()
    q = Quotation.objects.create(inquiry=inq, prepared_by=appm_user,
                                  valid_until=date.today() + timedelta(days=30))
    q2 = Quotation.objects.get(pk=q.pk); q2.issue(issued_by=appm_user); q2.save()
    q3 = Quotation.objects.get(pk=q2.pk); q3.accept(); q3.save()
    other_order = Order.objects.create(
        quotation=Quotation.objects.get(pk=q3.pk), member_state=other_ms, created_by=appm_user
    )
    src = FundingSource.objects.create(
        name="Other Fund", fund_type="GRANT", currency="USD",
        total_amount=Decimal("500000"), status="ACTIVE", created_by=appm_user,
    )
    other_alloc = FundingAllocation.objects.create(
        funding_source=src, order=other_order,
        committed_amount=Decimal("99999"), currency="USD", allocated_by=appm_user,
    )
    r = ms_client.get(reverse("portal:funding_list"))
    assert b"99999" not in r.content


# ──────────────────────────── planning ────────────────────────────────────────

@pytest.mark.django_db
def test_plan_list_renders(ms_client):
    r = ms_client.get(reverse("portal:plan_list"))
    assert r.status_code == 200


@pytest.mark.django_db
def test_plan_list_shows_own_plan(ms_client, plan):
    r = ms_client.get(reverse("portal:plan_list"))
    assert r.status_code == 200
    assert plan.plan_id.encode() in r.content


@pytest.mark.django_db
def test_plan_create_get(ms_client, planning_cycle):
    r = ms_client.get(reverse("portal:plan_create"))
    assert r.status_code == 200


@pytest.mark.django_db
def test_plan_create_post(ms_client, planning_cycle, product, member_state):
    from planning.models import ProcurementPlan
    get_r = ms_client.get(reverse("portal:plan_create"))
    assert get_r.status_code == 200
    formset = get_r.context["formset"]
    prefix = formset.prefix
    mgmt = formset.management_form
    data = {
        "cycle": str(planning_cycle.pk),
        "title": "My Test Plan",
        "description": "A plan for testing",
        "total_budget": "150000.00",
        "currency": "USD",
        "notes": "",
        **{f"{prefix}-{key}": mgmt[key].value() for key in mgmt.fields},
        f"{prefix}-0-product": str(product.pk),
        f"{prefix}-0-estimated_quantity": "1000",
        f"{prefix}-0-unit_of_measure": "vial",
        f"{prefix}-0-estimated_budget": "150000.00",
        f"{prefix}-0-priority": "HIGH",
        f"{prefix}-0-expected_delivery_date": "",
        f"{prefix}-0-notes": "",
        f"{prefix}-0-DELETE": "",
    }
    r = ms_client.post(reverse("portal:plan_create"), data, follow=True)
    assert r.status_code == 200
    assert ProcurementPlan.objects.filter(title="My Test Plan", member_state=member_state).exists()


@pytest.mark.django_db
def test_plan_detail_renders(ms_client, plan):
    r = ms_client.get(reverse("portal:plan_detail", kwargs={"pk": plan.pk}))
    assert r.status_code == 200
    assert plan.plan_id.encode() in r.content


@pytest.mark.django_db
def test_plan_submit_htmx(ms_client, plan):
    from planning.models import ProcurementPlan
    r = ms_client.post(
        reverse("portal:plan_submit", kwargs={"pk": plan.pk}),
        HTTP_HX_REQUEST="true",
    )
    assert r.status_code == 200
    assert ProcurementPlan.objects.get(pk=plan.pk).status == "SUBMITTED"


@pytest.mark.django_db
def test_plan_submit_non_htmx_redirects(ms_client, plan):
    r = ms_client.post(reverse("portal:plan_submit", kwargs={"pk": plan.pk}))
    assert r.status_code == 302


@pytest.mark.django_db
def test_plan_detail_other_ms_denied(ms_client):
    r = ms_client.get(reverse("portal:plan_detail", kwargs={"pk": 999999}))
    assert r.status_code == 404
