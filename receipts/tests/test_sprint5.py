"""
receipts/tests/test_sprint5.py
--------------------------------
Sprint 5 — M09 Receipt Confirmation + M10 Inspection Reporting tests.

Coverage targets:
  - ReceiptNote auto-ID, default status, FSM transitions + guards
  - ReceiptLineItem auto line_number, UoM default, BR-WF009-03 validation
  - InspectionReport auto-ID, default status, FSM transitions + guards
  - InspectionLineItem auto line_number
  - BR-WF010-02: fail_inspection blocked without non_conformance_notes
  - APPM admin actions: acknowledge, dispute, pass, fail, conditional
  - MS portal: submit actions, role gates, scoping, read-only after submit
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
from receipts.models import (
    ReceiptNote, ReceiptLineItem,
    InspectionReport, InspectionLineItem,
)
from receipts.admin import (
    ReceiptNoteAdmin, ReceiptNoteMSAdmin,
    InspectionReportAdmin, InspectionReportMSAdmin,
)
from appm.admin_sites import appm_admin, ms_portal


# ── Fixtures ─────────────────────────────────────────────────────

@pytest.fixture
def ms_ke(db):
    ms, _ = MemberState.objects.get_or_create(
        name="RctTestKenya",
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
        username="rct_test_cs",
        defaults=dict(is_staff=True, is_active=True),
    )
    u.groups.add(g)
    return u


@pytest.fixture
def consignee_user(db, ms_ke):
    g, _ = Group.objects.get_or_create(name="ms_consignee")
    u, _ = User.objects.get_or_create(
        username="rct_test_consignee",
        defaults=dict(is_active=True, member_state=ms_ke),
    )
    u.groups.add(g)
    if u.member_state != ms_ke:
        u.member_state = ms_ke
        u.save()
    return u


@pytest.fixture
def qa_user(db, ms_ke):
    g, _ = Group.objects.get_or_create(name="ms_qa")
    u, _ = User.objects.get_or_create(
        username="rct_test_qa",
        defaults=dict(is_active=True, member_state=ms_ke),
    )
    u.groups.add(g)
    if u.member_state != ms_ke:
        u.member_state = ms_ke
        u.save()
    return u


@pytest.fixture
def product(db):
    cat, _ = ProductCategory.objects.get_or_create(
        name="RctTestCat",
        defaults=dict(description="Test"),
    )
    prod, _ = Product.objects.get_or_create(
        name="RctTestProduct",
        defaults=dict(
            category=cat, unit_of_measure="Vial",
            status=Product.Status.ACTIVE,
        ),
    )
    return prod


@pytest.fixture
def arrived_shipment(db, ms_ke, product, appm_cs_user):
    """An ARRIVED shipment with one line item."""
    inq = Inquiry.objects.create(
        member_state=ms_ke, submitted_by=appm_cs_user,
        title="Rct Test Inquiry", description="Test",
        expected_delivery_date=date(2026, 6, 30), status="ACCEPTED",
    )
    InquiryLineItem.objects.create(
        inquiry=inq, product=product, quantity_requested=500,
    )
    quo = Quotation.objects.create(
        inquiry=inq, prepared_by=appm_cs_user,
        valid_until=date(2026, 3, 31), status="ACCEPTED",
    )
    qline = QuotationLineItem.objects.create(
        quotation=quo, product=product,
        quantity=500, unit_price=Decimal("2.00"),
    )
    order = Order.objects.create(
        quotation=quo, member_state=ms_ke,
        expected_delivery_date=date(2026, 5, 30),
        delivery_address="Test, Nairobi",
        created_by=appm_cs_user, status="IN_FULFILMENT",
    )
    oline = OrderLineItem.objects.create(
        order=order, quotation_line=qline, product=product,
        quantity_ordered=500, unit_price=Decimal("2.00"),
    )
    shp = Shipment.objects.create(
        order=order, member_state=ms_ke,
        scheduled_dispatch_date=date(2026, 3, 1),
        actual_dispatch_date=date(2026, 3, 3),
        estimated_arrival=date(2026, 4, 15),
        actual_arrival=date(2026, 4, 14),
        created_by=appm_cs_user, status="ARRIVED",
    )
    ShipmentLineItem.objects.create(
        shipment=shp, order_line=oline, product=product,
        quantity_shipped=500, batch_number="BATCH-TEST-01",
    )
    return shp


@pytest.fixture
def draft_receipt(db, arrived_shipment, ms_ke, consignee_user):
    rct = ReceiptNote.objects.create(
        shipment=arrived_shipment,
        member_state=ms_ke,
        receipt_date=date(2026, 4, 16),
        received_by=consignee_user,
        created_by=consignee_user,
    )
    return rct


@pytest.fixture
def acknowledged_receipt(db, draft_receipt, product):
    sl = draft_receipt.shipment.line_items.first()
    ReceiptLineItem.objects.create(
        receipt_note=draft_receipt, shipment_line=sl,
        product=product, quantity_received=500,
        batch_number="BATCH-TEST-01",
    )
    draft_receipt.submit()
    draft_receipt.save()
    rct = ReceiptNote.objects.get(pk=draft_receipt.pk)
    rct.acknowledge()
    rct.save()
    return ReceiptNote.objects.get(pk=rct.pk)


@pytest.fixture
def rf():
    return RequestFactory()


# ── ReceiptNote: auto-ID ──────────────────────────────────────────

@pytest.mark.django_db
def test_receipt_auto_id(draft_receipt):
    assert draft_receipt.receipt_id.startswith("RCT-")
    parts = draft_receipt.receipt_id.split("-")
    assert len(parts) == 3


@pytest.mark.django_db
def test_receipt_default_status(draft_receipt):
    assert draft_receipt.status == ReceiptNote.Status.DRAFT


# ── ReceiptNote: FSM ─────────────────────────────────────────────

@pytest.mark.django_db
def test_receipt_submit(draft_receipt):
    draft_receipt.submit()
    draft_receipt.save()
    rct = ReceiptNote.objects.get(pk=draft_receipt.pk)
    assert rct.status == ReceiptNote.Status.SUBMITTED


@pytest.mark.django_db
def test_receipt_acknowledge(draft_receipt):
    draft_receipt.submit()
    draft_receipt.save()
    rct = ReceiptNote.objects.get(pk=draft_receipt.pk)
    rct.acknowledge()
    rct.save()
    rct = ReceiptNote.objects.get(pk=rct.pk)
    assert rct.status == ReceiptNote.Status.ACKNOWLEDGED


@pytest.mark.django_db
def test_receipt_dispute(draft_receipt):
    draft_receipt.submit()
    draft_receipt.save()
    rct = ReceiptNote.objects.get(pk=draft_receipt.pk)
    rct.dispute(reason="Discrepancy detected")
    rct.save()
    rct = ReceiptNote.objects.get(pk=rct.pk)
    assert rct.status == ReceiptNote.Status.DISPUTED
    assert rct.dispute_reason == "Discrepancy detected"


@pytest.mark.django_db
def test_receipt_cannot_acknowledge_draft(draft_receipt):
    with pytest.raises(TransitionNotAllowed):
        draft_receipt.acknowledge()


# ── ReceiptLineItem ───────────────────────────────────────────────

@pytest.mark.django_db
def test_receipt_line_auto_line_number(draft_receipt, product):
    l1 = ReceiptLineItem.objects.create(
        receipt_note=draft_receipt, product=product, quantity_received=100,
    )
    l2 = ReceiptLineItem.objects.create(
        receipt_note=draft_receipt, product=product, quantity_received=200,
    )
    assert l1.line_number == 1
    assert l2.line_number == 2


@pytest.mark.django_db
def test_receipt_line_uom_from_product(draft_receipt, product):
    line = ReceiptLineItem.objects.create(
        receipt_note=draft_receipt, product=product, quantity_received=50,
    )
    assert line.unit_of_measure == "Vial"


@pytest.mark.django_db
def test_receipt_line_qty_exceeds_shipped_raises(draft_receipt, arrived_shipment, product):
    """BR-WF009-03: quantity_received <= quantity_shipped."""
    sl = arrived_shipment.line_items.first()
    line = ReceiptLineItem(
        receipt_note=draft_receipt, shipment_line=sl,
        product=product, quantity_received=sl.quantity_shipped + 1,
    )
    with pytest.raises(ValidationError) as exc_info:
        line.clean()
    assert "BR-WF009-03" in str(exc_info.value)


# ── InspectionReport: auto-ID + FSM ──────────────────────────────

@pytest.mark.django_db
def test_inspection_auto_id(acknowledged_receipt, ms_ke, qa_user):
    ins = InspectionReport.objects.create(
        receipt_note=acknowledged_receipt,
        member_state=ms_ke,
        inspection_date=date(2026, 4, 18),
        inspector=qa_user,
    )
    assert ins.inspection_id.startswith("INS-")
    parts = ins.inspection_id.split("-")
    assert len(parts) == 3


@pytest.mark.django_db
def test_inspection_default_status(acknowledged_receipt, ms_ke, qa_user):
    ins = InspectionReport.objects.create(
        receipt_note=acknowledged_receipt,
        member_state=ms_ke,
        inspection_date=date(2026, 4, 18),
        inspector=qa_user,
    )
    assert ins.status == InspectionReport.Status.DRAFT


@pytest.mark.django_db
def test_inspection_submit_pass_fail_conditional(acknowledged_receipt, ms_ke, qa_user, appm_cs_user, product):
    ins = InspectionReport.objects.create(
        receipt_note=acknowledged_receipt,
        member_state=ms_ke,
        inspection_date=date(2026, 4, 18),
        inspector=qa_user,
        non_conformance_notes="Minor packaging damage observed.",
    )
    InspectionLineItem.objects.create(
        inspection_report=ins, product=product,
        quantity_inspected=500, result="PASS",
    )
    ins.submit()
    ins.save()
    ins = InspectionReport.objects.get(pk=ins.pk)
    assert ins.status == InspectionReport.Status.SUBMITTED

    ins.fail_inspection(reviewed_by=appm_cs_user)
    ins.save()
    ins = InspectionReport.objects.get(pk=ins.pk)
    assert ins.status == InspectionReport.Status.FAILED
    assert ins.overall_result == InspectionReport.OverallResult.FAIL
    assert ins.reviewed_by == appm_cs_user


@pytest.mark.django_db
def test_inspection_conditional_pass(acknowledged_receipt, ms_ke, qa_user, appm_cs_user, product):
    ins = InspectionReport.objects.create(
        receipt_note=acknowledged_receipt,
        member_state=ms_ke,
        inspection_date=date(2026, 4, 18),
        inspector=qa_user,
    )
    InspectionLineItem.objects.create(
        inspection_report=ins, product=product,
        quantity_inspected=500, result="CONDITIONAL",
    )
    ins.submit()
    ins.save()
    ins = InspectionReport.objects.get(pk=ins.pk)
    ins.conditional_pass(reviewed_by=appm_cs_user)
    ins.save()
    ins = InspectionReport.objects.get(pk=ins.pk)
    assert ins.status == InspectionReport.Status.CONDITIONAL
    assert ins.overall_result == InspectionReport.OverallResult.CONDITIONAL


@pytest.mark.django_db
def test_inspection_cannot_submit_twice(acknowledged_receipt, ms_ke, qa_user, product):
    ins = InspectionReport.objects.create(
        receipt_note=acknowledged_receipt,
        member_state=ms_ke,
        inspection_date=date(2026, 4, 18),
        inspector=qa_user,
    )
    ins.submit()
    ins.save()
    ins = InspectionReport.objects.get(pk=ins.pk)
    with pytest.raises(TransitionNotAllowed):
        ins.submit()


# ── InspectionLineItem ────────────────────────────────────────────

@pytest.mark.django_db
def test_inspection_line_auto_line_number(acknowledged_receipt, ms_ke, qa_user, product):
    ins = InspectionReport.objects.create(
        receipt_note=acknowledged_receipt,
        member_state=ms_ke,
        inspection_date=date(2026, 4, 18),
        inspector=qa_user,
    )
    l1 = InspectionLineItem.objects.create(
        inspection_report=ins, product=product, quantity_inspected=100, result="PASS",
    )
    l2 = InspectionLineItem.objects.create(
        inspection_report=ins, product=product, quantity_inspected=200, result="PASS",
    )
    assert l1.line_number == 1
    assert l2.line_number == 2


# ── Admin actions: APPM back-office ──────────────────────────────

_MSG = type("M", (), {"add": lambda *a: None})()


@pytest.mark.django_db
def test_admin_acknowledge_action(rf, draft_receipt, appm_cs_user):
    draft_receipt.submit()
    draft_receipt.save()
    request = rf.post("/")
    request.user = appm_cs_user
    request._messages = _MSG
    admin_inst = ReceiptNoteAdmin(ReceiptNote, appm_admin)
    qs = ReceiptNote.objects.filter(pk=draft_receipt.pk)
    admin_inst.acknowledge_action(request, qs)
    rct = ReceiptNote.objects.get(pk=draft_receipt.pk)
    assert rct.status == ReceiptNote.Status.ACKNOWLEDGED


@pytest.mark.django_db
def test_admin_fail_action_requires_non_conformance_notes(
    rf, acknowledged_receipt, appm_cs_user, ms_ke, qa_user, product
):
    """BR-WF010-02: fail blocked without non_conformance_notes."""
    ins = InspectionReport.objects.create(
        receipt_note=acknowledged_receipt,
        member_state=ms_ke,
        inspection_date=date(2026, 4, 18),
        inspector=qa_user,
        # no non_conformance_notes
    )
    ins.submit()
    ins.save()
    request = rf.post("/")
    request.user = appm_cs_user
    request._messages = _MSG
    admin_inst = InspectionReportAdmin(InspectionReport, appm_admin)
    qs = InspectionReport.objects.filter(pk=ins.pk)
    admin_inst.fail_action(request, qs)
    ins = InspectionReport.objects.get(pk=ins.pk)
    # Should NOT have been failed
    assert ins.status == InspectionReport.Status.SUBMITTED


# ── MS portal: role gate and scoping ─────────────────────────────

@pytest.mark.django_db
def test_ms_portal_receipt_submit_requires_consignee_role(
    rf, draft_receipt, qa_user
):
    """Non-consignee cannot submit receipt (BR-WF009-01)."""
    ReceiptLineItem.objects.create(
        receipt_note=draft_receipt,
        product=draft_receipt.shipment.line_items.first().product,
        quantity_received=100,
    )
    request = rf.post("/")
    request.user = qa_user  # qa, not consignee
    request._messages = _MSG
    admin_inst = ReceiptNoteMSAdmin(ReceiptNote, ms_portal)
    qs = ReceiptNote.objects.filter(pk=draft_receipt.pk)
    admin_inst.submit_action(request, qs)
    draft_receipt = ReceiptNote.objects.get(pk=draft_receipt.pk)
    assert draft_receipt.status == ReceiptNote.Status.DRAFT


@pytest.mark.django_db
def test_ms_portal_receipt_scoped(rf, draft_receipt, consignee_user):
    request = rf.get("/")
    request.user = consignee_user
    admin_inst = ReceiptNoteMSAdmin(ReceiptNote, ms_portal)
    qs = admin_inst.get_queryset(request)
    assert draft_receipt in qs


@pytest.mark.django_db
def test_ms_portal_receipt_no_change_after_submit(rf, draft_receipt, consignee_user):
    draft_receipt.submit()
    draft_receipt.save()
    rct = ReceiptNote.objects.get(pk=draft_receipt.pk)
    request = rf.get("/")
    request.user = consignee_user
    admin_inst = ReceiptNoteMSAdmin(ReceiptNote, ms_portal)
    assert not admin_inst.has_change_permission(request, rct)


@pytest.mark.django_db
def test_ms_portal_inspection_submit_requires_qa_role(
    rf, acknowledged_receipt, consignee_user, ms_ke, product
):
    """Non-QA cannot submit inspection (BR-WF010-01)."""
    ins = InspectionReport.objects.create(
        receipt_note=acknowledged_receipt,
        member_state=ms_ke,
        inspection_date=date(2026, 4, 18),
        inspector=consignee_user,
    )
    InspectionLineItem.objects.create(
        inspection_report=ins, product=product, quantity_inspected=100,
    )
    request = rf.post("/")
    request.user = consignee_user  # not qa
    request._messages = _MSG
    admin_inst = InspectionReportMSAdmin(InspectionReport, ms_portal)
    qs = InspectionReport.objects.filter(pk=ins.pk)
    admin_inst.submit_action(request, qs)
    ins = InspectionReport.objects.get(pk=ins.pk)
    assert ins.status == InspectionReport.Status.DRAFT
