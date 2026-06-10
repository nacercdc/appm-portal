"""
shipments/tests/test_sprint4.py
---------------------------------
Sprint 4 — M08 Shipment & Delivery Tracking tests.

Coverage targets:
  - Shipment auto-ID generation
  - FSM all valid transitions: SCHEDULED->DISPATCHED->IN_TRANSIT->ARRIVED->DELIVERED
  - FSM delay detour: DISPATCHED->DELAYED->IN_TRANSIT
  - FSM guards (invalid transitions raise)
  - ShipmentLineItem auto line_number, UoM default
  - Business rule: quantity_shipped <= remaining undelivered (BR-WF008-05)
  - dispatch() triggers order.start_fulfilment() on first dispatch
  - mark_arrived() updates quantity_delivered on OrderLineItem (BR-WF008-06)
  - APPM admin actions: dispatch, mark_in_transit, mark_delayed, mark_arrived, mark_delivered, cancel
  - APPM admin: only appm_logistics group may update status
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
from shipments.models import Shipment, ShipmentLineItem
from shipments.admin import ShipmentAdmin, ShipmentMSAdmin
from appm.admin_sites import appm_admin, ms_portal


# ── Fixtures ─────────────────────────────────────────────────────

@pytest.fixture
def ms_ke(db):
    ms, _ = MemberState.objects.get_or_create(
        name="ShipTestKenya",
        defaults=dict(
            country="Kenya", region="East Africa", base_currency="USD",
            status="ACTIVE",
            agreement_status=MemberState.AgreementStatus.ACCEPTED,
        ),
    )
    return ms


@pytest.fixture
def logistics_user(db):
    g, _ = Group.objects.get_or_create(name="appm_logistics")
    u, _ = User.objects.get_or_create(
        username="shp_test_logistics",
        defaults=dict(is_staff=True, is_active=True),
    )
    u.groups.add(g)
    return u


@pytest.fixture
def appm_cs_user(db):
    g, _ = Group.objects.get_or_create(name="appm_cs")
    u, _ = User.objects.get_or_create(
        username="shp_test_cs",
        defaults=dict(is_staff=True, is_active=True),
    )
    u.groups.add(g)
    return u


@pytest.fixture
def ms_user(db, ms_ke):
    u, _ = User.objects.get_or_create(
        username="shp_test_ms",
        defaults=dict(is_active=True, member_state=ms_ke),
    )
    if u.member_state != ms_ke:
        u.member_state = ms_ke
        u.save()
    return u


@pytest.fixture
def product(db):
    cat, _ = ProductCategory.objects.get_or_create(
        name="ShipTestCat",
        defaults=dict(description="Test"),
    )
    prod, _ = Product.objects.get_or_create(
        name="ShipTestProduct",
        defaults=dict(
            category=cat, unit_of_measure="Vial",
            status=Product.Status.ACTIVE,
        ),
    )
    return prod


@pytest.fixture
def confirmed_order(db, ms_ke, product, appm_cs_user):
    """A CONFIRMED order with one line item ready for shipment."""
    inq = Inquiry.objects.create(
        member_state=ms_ke, submitted_by=appm_cs_user,
        title="Shipment Test Inquiry", description="Test",
        expected_delivery_date=date(2026, 6, 30),
        status="ACCEPTED",
    )
    InquiryLineItem.objects.create(
        inquiry=inq, product=product,
        quantity_requested=1000, unit_of_measure="Vial",
    )
    quo = Quotation.objects.create(
        inquiry=inq, prepared_by=appm_cs_user,
        valid_until=date(2026, 3, 31), status="ACCEPTED",
    )
    qline = QuotationLineItem.objects.create(
        quotation=quo, product=product,
        quantity=1000, unit_price=Decimal("5.00"),
    )
    order = Order.objects.create(
        quotation=quo, member_state=ms_ke,
        expected_delivery_date=date(2026, 5, 30),
        delivery_address="Test, Nairobi",
        created_by=appm_cs_user,
        status="CONFIRMED",
    )
    OrderLineItem.objects.create(
        order=order, quotation_line=qline, product=product,
        quantity_ordered=1000, unit_price=Decimal("5.00"),
    )
    return order


@pytest.fixture
def scheduled_shipment(db, confirmed_order, ms_ke, logistics_user):
    shp = Shipment.objects.create(
        order=confirmed_order, member_state=ms_ke,
        carrier="Test Carrier",
        scheduled_dispatch_date=date(2026, 3, 1),
        estimated_arrival=date(2026, 4, 15),
        created_by=logistics_user,
    )
    return shp


@pytest.fixture
def rf():
    return RequestFactory()


# ── Auto-ID ───────────────────────────────────────────────────────

@pytest.mark.django_db
def test_shipment_auto_id(scheduled_shipment):
    assert scheduled_shipment.shipment_id.startswith("SHP-")
    parts = scheduled_shipment.shipment_id.split("-")
    assert len(parts) == 3
    assert parts[1].isdigit()
    assert parts[2].isdigit()


# ── Default status ────────────────────────────────────────────────

@pytest.mark.django_db
def test_shipment_default_status(scheduled_shipment):
    assert scheduled_shipment.status == Shipment.Status.SCHEDULED


# ── FSM: full happy path ──────────────────────────────────────────

@pytest.mark.django_db
def test_shipment_dispatch(scheduled_shipment, confirmed_order):
    """Dispatch moves shipment to DISPATCHED and order to IN_FULFILMENT."""
    # Add a line item so dispatch is valid (BR-WF008-03)
    ol = confirmed_order.line_items.first()
    ShipmentLineItem.objects.create(
        shipment=scheduled_shipment, order_line=ol,
        product=ol.product, quantity_shipped=500,
    )
    scheduled_shipment.dispatch()
    scheduled_shipment.save()
    shp = Shipment.objects.get(pk=scheduled_shipment.pk)
    assert shp.status == Shipment.Status.DISPATCHED
    assert shp.actual_dispatch_date is not None
    order = Order.objects.get(pk=confirmed_order.pk)
    assert order.status == Order.Status.IN_FULFILMENT


@pytest.mark.django_db
def test_shipment_in_transit(scheduled_shipment, confirmed_order):
    ol = confirmed_order.line_items.first()
    ShipmentLineItem.objects.create(
        shipment=scheduled_shipment, order_line=ol,
        product=ol.product, quantity_shipped=500,
    )
    scheduled_shipment.dispatch()
    scheduled_shipment.save()
    shp = Shipment.objects.get(pk=scheduled_shipment.pk)
    shp.mark_in_transit()
    shp.save()
    shp = Shipment.objects.get(pk=shp.pk)
    assert shp.status == Shipment.Status.IN_TRANSIT


@pytest.mark.django_db
def test_shipment_arrived_updates_delivered_qty(scheduled_shipment, confirmed_order):
    """mark_arrived() updates quantity_delivered on OrderLineItem."""
    ol = confirmed_order.line_items.first()
    ShipmentLineItem.objects.create(
        shipment=scheduled_shipment, order_line=ol,
        product=ol.product, quantity_shipped=1000,
    )
    scheduled_shipment.dispatch()
    scheduled_shipment.save()
    shp = Shipment.objects.get(pk=scheduled_shipment.pk)
    shp.mark_in_transit()
    shp.save()
    shp = Shipment.objects.get(pk=shp.pk)
    shp.actual_arrival = date(2026, 4, 14)
    shp.mark_arrived()
    shp.save()
    shp = Shipment.objects.get(pk=shp.pk)
    assert shp.status == Shipment.Status.ARRIVED
    ol.refresh_from_db()
    assert ol.quantity_delivered == 1000


@pytest.mark.django_db
def test_shipment_delivered(scheduled_shipment, confirmed_order):
    ol = confirmed_order.line_items.first()
    ShipmentLineItem.objects.create(
        shipment=scheduled_shipment, order_line=ol,
        product=ol.product, quantity_shipped=500,
    )
    scheduled_shipment.dispatch()
    scheduled_shipment.save()
    shp = Shipment.objects.get(pk=scheduled_shipment.pk)
    shp.mark_in_transit()
    shp.save()
    shp = Shipment.objects.get(pk=shp.pk)
    shp.actual_arrival = date(2026, 4, 14)
    shp.mark_arrived()
    shp.save()
    shp = Shipment.objects.get(pk=shp.pk)
    shp.mark_delivered()
    shp.save()
    shp = Shipment.objects.get(pk=shp.pk)
    assert shp.status == Shipment.Status.DELIVERED


# ── FSM: delay detour ─────────────────────────────────────────────

@pytest.mark.django_db
def test_shipment_delay_and_resume(scheduled_shipment, confirmed_order):
    ol = confirmed_order.line_items.first()
    ShipmentLineItem.objects.create(
        shipment=scheduled_shipment, order_line=ol,
        product=ol.product, quantity_shipped=500,
    )
    scheduled_shipment.dispatch()
    scheduled_shipment.save()
    shp = Shipment.objects.get(pk=scheduled_shipment.pk)
    shp.mark_delayed(reason="Port congestion")
    shp.save()
    shp = Shipment.objects.get(pk=shp.pk)
    assert shp.status == Shipment.Status.DELAYED
    assert shp.delay_reason == "Port congestion"
    shp.resume()
    shp.save()
    shp = Shipment.objects.get(pk=shp.pk)
    assert shp.status == Shipment.Status.IN_TRANSIT


# ── FSM: cancellation ─────────────────────────────────────────────

@pytest.mark.django_db
def test_shipment_cancel_from_scheduled(scheduled_shipment):
    scheduled_shipment.cancel(reason="No longer needed")
    scheduled_shipment.save()
    shp = Shipment.objects.get(pk=scheduled_shipment.pk)
    assert shp.status == Shipment.Status.CANCELLED
    assert shp.cancellation_reason == "No longer needed"


# ── FSM guards ────────────────────────────────────────────────────

@pytest.mark.django_db
def test_shipment_cannot_dispatch_twice(scheduled_shipment, confirmed_order):
    ol = confirmed_order.line_items.first()
    ShipmentLineItem.objects.create(
        shipment=scheduled_shipment, order_line=ol,
        product=ol.product, quantity_shipped=500,
    )
    scheduled_shipment.dispatch()
    scheduled_shipment.save()
    shp = Shipment.objects.get(pk=scheduled_shipment.pk)
    with pytest.raises(TransitionNotAllowed):
        shp.dispatch()


@pytest.mark.django_db
def test_shipment_cannot_cancel_arrived(scheduled_shipment, confirmed_order):
    ol = confirmed_order.line_items.first()
    ShipmentLineItem.objects.create(
        shipment=scheduled_shipment, order_line=ol,
        product=ol.product, quantity_shipped=500,
    )
    scheduled_shipment.dispatch()
    scheduled_shipment.save()
    shp = Shipment.objects.get(pk=scheduled_shipment.pk)
    shp.mark_in_transit()
    shp.save()
    shp = Shipment.objects.get(pk=shp.pk)
    shp.actual_arrival = date(2026, 4, 14)
    shp.mark_arrived()
    shp.save()
    shp = Shipment.objects.get(pk=shp.pk)
    with pytest.raises(TransitionNotAllowed):
        shp.cancel()


# ── ShipmentLineItem ──────────────────────────────────────────────

@pytest.mark.django_db
def test_shipment_line_auto_line_number(scheduled_shipment, confirmed_order, product):
    ol = confirmed_order.line_items.first()
    l1 = ShipmentLineItem.objects.create(
        shipment=scheduled_shipment, product=product,
        quantity_shipped=100,
    )
    l2 = ShipmentLineItem.objects.create(
        shipment=scheduled_shipment, product=product,
        quantity_shipped=200,
    )
    assert l1.line_number == 1
    assert l2.line_number == 2


@pytest.mark.django_db
def test_shipment_line_uom_from_product(scheduled_shipment, product):
    line = ShipmentLineItem.objects.create(
        shipment=scheduled_shipment, product=product,
        quantity_shipped=50,
    )
    assert line.unit_of_measure == "Vial"


@pytest.mark.django_db
def test_shipment_line_quantity_exceeds_remaining_raises(scheduled_shipment, confirmed_order):
    ol = confirmed_order.line_items.first()  # quantity_ordered=1000, delivered=0
    line = ShipmentLineItem(
        shipment=scheduled_shipment, order_line=ol,
        product=ol.product, quantity_shipped=1001,
    )
    with pytest.raises(ValidationError) as exc_info:
        line.clean()
    assert "BR-WF008-05" in str(exc_info.value)


# ── Admin actions: APPM back-office ──────────────────────────────

_MSG = type("M", (), {"add": lambda *a: None})()


@pytest.mark.django_db
def test_admin_dispatch_requires_logistics(rf, scheduled_shipment, ms_user, confirmed_order):
    """Non-logistics user cannot dispatch."""
    ol = confirmed_order.line_items.first()
    ShipmentLineItem.objects.create(
        shipment=scheduled_shipment, order_line=ol,
        product=ol.product, quantity_shipped=500,
    )
    request = rf.post("/")
    request.user = ms_user
    request._messages = _MSG
    admin_inst = ShipmentAdmin(Shipment, appm_admin)
    qs = Shipment.objects.filter(pk=scheduled_shipment.pk)
    admin_inst.dispatch_action(request, qs)
    scheduled_shipment = Shipment.objects.get(pk=scheduled_shipment.pk)
    assert scheduled_shipment.status == Shipment.Status.SCHEDULED


@pytest.mark.django_db
def test_admin_dispatch_action(rf, scheduled_shipment, logistics_user, confirmed_order):
    ol = confirmed_order.line_items.first()
    ShipmentLineItem.objects.create(
        shipment=scheduled_shipment, order_line=ol,
        product=ol.product, quantity_shipped=500,
    )
    request = rf.post("/")
    request.user = logistics_user
    request._messages = _MSG
    admin_inst = ShipmentAdmin(Shipment, appm_admin)
    qs = Shipment.objects.filter(pk=scheduled_shipment.pk)
    admin_inst.dispatch_action(request, qs)
    shp = Shipment.objects.get(pk=scheduled_shipment.pk)
    assert shp.status == Shipment.Status.DISPATCHED


@pytest.mark.django_db
def test_admin_dispatch_no_line_items_blocked(rf, scheduled_shipment, logistics_user):
    """Dispatch blocked if no line items (BR-WF008-03)."""
    request = rf.post("/")
    request.user = logistics_user
    request._messages = _MSG
    admin_inst = ShipmentAdmin(Shipment, appm_admin)
    qs = Shipment.objects.filter(pk=scheduled_shipment.pk)
    admin_inst.dispatch_action(request, qs)
    scheduled_shipment = Shipment.objects.get(pk=scheduled_shipment.pk)
    assert scheduled_shipment.status == Shipment.Status.SCHEDULED


@pytest.mark.django_db
def test_admin_cancel_action(rf, scheduled_shipment, logistics_user):
    request = rf.post("/")
    request.user = logistics_user
    request._messages = _MSG
    admin_inst = ShipmentAdmin(Shipment, appm_admin)
    qs = Shipment.objects.filter(pk=scheduled_shipment.pk)
    admin_inst.cancel_action(request, qs)
    shp = Shipment.objects.get(pk=scheduled_shipment.pk)
    assert shp.status == Shipment.Status.CANCELLED


# ── MS portal: read-only, scoped ─────────────────────────────────

@pytest.mark.django_db
def test_ms_portal_shipment_queryset_scoped(rf, scheduled_shipment, ms_user):
    request = rf.get("/")
    request.user = ms_user
    admin_inst = ShipmentMSAdmin(Shipment, ms_portal)
    qs = admin_inst.get_queryset(request)
    assert scheduled_shipment in qs


@pytest.mark.django_db
def test_ms_portal_shipment_no_add(rf, ms_user):
    request = rf.get("/")
    request.user = ms_user
    admin_inst = ShipmentMSAdmin(Shipment, ms_portal)
    assert not admin_inst.has_add_permission(request)


@pytest.mark.django_db
def test_ms_portal_shipment_no_change(rf, ms_user, scheduled_shipment):
    request = rf.get("/")
    request.user = ms_user
    admin_inst = ShipmentMSAdmin(Shipment, ms_portal)
    assert not admin_inst.has_change_permission(request, scheduled_shipment)
