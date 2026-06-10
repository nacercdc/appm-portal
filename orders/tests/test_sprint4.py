"""
orders/tests/test_sprint4.py
-----------------------------
Sprint 4 — M07 Order Management tests.

Coverage targets:
  - Order auto-ID generation
  - FSM all valid transitions
  - FSM guards (invalid transitions raise)
  - OrderLineItem auto line_number, UoM default, total_price
  - Business rule: quantity_delivered <= quantity_ordered (BR-WF007-05)
  - is_fully_delivered property
  - APPM admin actions: confirm, cancel
  - APPM admin: only appm_cs may confirm/cancel
  - MS portal: read-only, scoped to own MS
"""
import pytest
from datetime import date
from decimal import Decimal
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.test import RequestFactory
from django_fsm import TransitionNotAllowed

from members.models import MemberState, User
from catalogue.models import ProductCategory, Product
from inquiries.models import Inquiry, InquiryLineItem
from quotations.models import Quotation, QuotationLineItem
from orders.models import Order, OrderLineItem
from orders.admin import OrderAdmin, OrderMSAdmin
from appm.admin_sites import appm_admin, ms_portal


# ── Fixtures ─────────────────────────────────────────────────────

@pytest.fixture
def ms_ke(db):
    ms, _ = MemberState.objects.get_or_create(
        name="OrderTestKenya",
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
        username="order_test_cs",
        defaults=dict(is_staff=True, is_active=True),
    )
    u.groups.add(g)
    return u


@pytest.fixture
def ms_user(db, ms_ke):
    u, _ = User.objects.get_or_create(
        username="order_test_ms",
        defaults=dict(is_active=True, member_state=ms_ke),
    )
    if u.member_state != ms_ke:
        u.member_state = ms_ke
        u.save()
    return u


@pytest.fixture
def product(db):
    cat, _ = ProductCategory.objects.get_or_create(
        name="OrderTestCat",
        defaults=dict(description="Test category"),
    )
    prod, _ = Product.objects.get_or_create(
        name="OrderTestProduct",
        defaults=dict(
            category=cat, unit_of_measure="Tablet",
            status=Product.Status.ACTIVE,
        ),
    )
    return prod


@pytest.fixture
def accepted_quotation(db, ms_ke, product, appm_cs_user):
    """Create an ACCEPTED quotation ready for order creation."""
    inq = Inquiry.objects.create(
        member_state=ms_ke,
        submitted_by=appm_cs_user,
        title="Order Test Inquiry",
        description="Test",
        expected_delivery_date=date(2026, 6, 30),
        status="ACCEPTED",
    )
    InquiryLineItem.objects.create(
        inquiry=inq, product=product,
        quantity_requested=1000, unit_of_measure="Tablet",
    )
    quo = Quotation.objects.create(
        inquiry=inq,
        prepared_by=appm_cs_user,
        valid_until=date(2026, 3, 31),
        status="ACCEPTED",
    )
    QuotationLineItem.objects.create(
        quotation=quo, product=product,
        quantity=1000, unit_price=Decimal("0.50"),
    )
    return quo


@pytest.fixture
def pending_order(db, accepted_quotation, ms_ke, appm_cs_user):
    order = Order.objects.create(
        quotation=accepted_quotation,
        member_state=ms_ke,
        expected_delivery_date=date(2026, 5, 30),
        delivery_address="Test Address, Nairobi",
        created_by=appm_cs_user,
    )
    return order


@pytest.fixture
def rf():
    return RequestFactory()


# ── Auto-ID ───────────────────────────────────────────────────────

@pytest.mark.django_db
def test_order_auto_id(pending_order):
    assert pending_order.order_id.startswith("ORD-")
    parts = pending_order.order_id.split("-")
    assert len(parts) == 3
    assert parts[1].isdigit()
    assert parts[2].isdigit()


# ── Default status ────────────────────────────────────────────────

@pytest.mark.django_db
def test_order_default_status(pending_order):
    assert pending_order.status == Order.Status.PENDING


# ── FSM transitions ───────────────────────────────────────────────

@pytest.mark.django_db
def test_order_confirm(pending_order, appm_cs_user):
    pending_order.confirm(confirmed_by=appm_cs_user)
    pending_order.save()
    order = Order.objects.get(pk=pending_order.pk)
    assert order.status == Order.Status.CONFIRMED
    assert order.confirmed_by == appm_cs_user
    assert order.confirmed_at is not None


@pytest.mark.django_db
def test_order_confirm_then_start_fulfilment(pending_order, appm_cs_user):
    pending_order.confirm(confirmed_by=appm_cs_user)
    pending_order.save()
    order = Order.objects.get(pk=pending_order.pk)
    order.start_fulfilment()
    order.save()
    order = Order.objects.get(pk=order.pk)
    assert order.status == Order.Status.IN_FULFILMENT


@pytest.mark.django_db
def test_order_complete(pending_order, appm_cs_user):
    pending_order.confirm(confirmed_by=appm_cs_user)
    pending_order.save()
    order = Order.objects.get(pk=pending_order.pk)
    order.start_fulfilment()
    order.save()
    order = Order.objects.get(pk=order.pk)
    order.complete()
    order.save()
    order = Order.objects.get(pk=order.pk)
    assert order.status == Order.Status.COMPLETED


@pytest.mark.django_db
def test_order_cancel_from_pending(pending_order, appm_cs_user):
    pending_order.cancel(reason="Test cancellation", cancelled_by=appm_cs_user)
    pending_order.save()
    order = Order.objects.get(pk=pending_order.pk)
    assert order.status == Order.Status.CANCELLED
    assert order.cancellation_reason == "Test cancellation"
    assert order.cancelled_by == appm_cs_user


@pytest.mark.django_db
def test_order_cancel_from_confirmed(pending_order, appm_cs_user):
    pending_order.confirm(confirmed_by=appm_cs_user)
    pending_order.save()
    order = Order.objects.get(pk=pending_order.pk)
    order.cancel(reason="Cancelled after confirmation", cancelled_by=appm_cs_user)
    order.save()
    order = Order.objects.get(pk=order.pk)
    assert order.status == Order.Status.CANCELLED


# ── FSM guards ────────────────────────────────────────────────────

@pytest.mark.django_db
def test_order_cannot_cancel_in_fulfilment(pending_order, appm_cs_user):
    pending_order.confirm(confirmed_by=appm_cs_user)
    pending_order.save()
    order = Order.objects.get(pk=pending_order.pk)
    order.start_fulfilment()
    order.save()
    order = Order.objects.get(pk=order.pk)
    with pytest.raises(TransitionNotAllowed):
        order.cancel()


@pytest.mark.django_db
def test_order_cannot_start_fulfilment_from_pending(pending_order):
    with pytest.raises(TransitionNotAllowed):
        pending_order.start_fulfilment()


@pytest.mark.django_db
def test_order_cannot_complete_from_confirmed(pending_order, appm_cs_user):
    pending_order.confirm(confirmed_by=appm_cs_user)
    pending_order.save()
    order = Order.objects.get(pk=pending_order.pk)
    with pytest.raises(TransitionNotAllowed):
        order.complete()


# ── OrderLineItem ─────────────────────────────────────────────────

@pytest.mark.django_db
def test_order_line_item_auto_line_number(pending_order, product):
    l1 = OrderLineItem.objects.create(
        order=pending_order, product=product,
        quantity_ordered=100, unit_price=Decimal("1.00"),
    )
    l2 = OrderLineItem.objects.create(
        order=pending_order, product=product,
        quantity_ordered=200, unit_price=Decimal("2.00"),
    )
    assert l1.line_number == 1
    assert l2.line_number == 2


@pytest.mark.django_db
def test_order_line_item_total_price(pending_order, product):
    line = OrderLineItem.objects.create(
        order=pending_order, product=product,
        quantity_ordered=500, unit_price=Decimal("0.50"),
    )
    assert line.total_price == Decimal("250.00")


@pytest.mark.django_db
def test_order_line_item_uom_from_product(pending_order, product):
    line = OrderLineItem.objects.create(
        order=pending_order, product=product,
        quantity_ordered=100, unit_price=Decimal("1.00"),
    )
    assert line.unit_of_measure == "Tablet"


@pytest.mark.django_db
def test_order_line_item_delivered_exceeds_ordered_raises(pending_order, product):
    line = OrderLineItem.objects.create(
        order=pending_order, product=product,
        quantity_ordered=100, unit_price=Decimal("1.00"),
    )
    line.quantity_delivered = 101
    with pytest.raises(ValidationError) as exc_info:
        line.clean()
    assert "BR-WF007-05" in str(exc_info.value)


@pytest.mark.django_db
def test_order_line_item_is_fully_delivered(pending_order, product):
    line = OrderLineItem.objects.create(
        order=pending_order, product=product,
        quantity_ordered=100, unit_price=Decimal("1.00"),
    )
    assert not line.is_fully_delivered
    line.quantity_delivered = 100
    line.save()
    assert line.is_fully_delivered


# ── Admin actions: APPM back-office ──────────────────────────────

_MSG = type("M", (), {"add": lambda *a: None})()


@pytest.mark.django_db
def test_admin_confirm_action_requires_appm_cs(rf, pending_order, ms_user):
    """Non-CS user cannot confirm."""
    request = rf.post("/")
    request.user = ms_user
    request._messages = _MSG
    admin_inst = OrderAdmin(Order, appm_admin)
    qs = Order.objects.filter(pk=pending_order.pk)
    admin_inst.confirm_action(request, qs)
    pending_order = Order.objects.get(pk=pending_order.pk)
    assert pending_order.status == Order.Status.PENDING


@pytest.mark.django_db
def test_admin_confirm_action_appm_cs(rf, pending_order, appm_cs_user):
    request = rf.post("/")
    request.user = appm_cs_user
    request._messages = _MSG
    admin_inst = OrderAdmin(Order, appm_admin)
    qs = Order.objects.filter(pk=pending_order.pk)
    admin_inst.confirm_action(request, qs)
    order = Order.objects.get(pk=pending_order.pk)
    assert order.status == Order.Status.CONFIRMED


@pytest.mark.django_db
def test_admin_cancel_action_appm_cs(rf, pending_order, appm_cs_user):
    request = rf.post("/")
    request.user = appm_cs_user
    request._messages = _MSG
    admin_inst = OrderAdmin(Order, appm_admin)
    qs = Order.objects.filter(pk=pending_order.pk)
    admin_inst.cancel_action(request, qs)
    order = Order.objects.get(pk=pending_order.pk)
    assert order.status == Order.Status.CANCELLED


# ── MS portal: read-only, scoped ─────────────────────────────────

@pytest.mark.django_db
def test_ms_portal_order_queryset_scoped(rf, pending_order, ms_user):
    request = rf.get("/")
    request.user = ms_user
    admin_inst = OrderMSAdmin(Order, ms_portal)
    qs = admin_inst.get_queryset(request)
    assert pending_order in qs


@pytest.mark.django_db
def test_ms_portal_order_no_add(rf, ms_user):
    request = rf.get("/")
    request.user = ms_user
    admin_inst = OrderMSAdmin(Order, ms_portal)
    assert not admin_inst.has_add_permission(request)


@pytest.mark.django_db
def test_ms_portal_order_no_change(rf, ms_user, pending_order):
    request = rf.get("/")
    request.user = ms_user
    admin_inst = OrderMSAdmin(Order, ms_portal)
    assert not admin_inst.has_change_permission(request, pending_order)
