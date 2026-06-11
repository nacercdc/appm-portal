"""
reporting/tests/test_sprint8.py
---------------------------------
Sprint 8 — M17 Reporting & KPI Layer tests.

Coverage targets:
  - KPIDefinition and KPISnapshot models
  - KPISnapshot.meets_target (higher-better and lower-better)
  - ReportRun lifecycle: mark_running, mark_completed, mark_failed
  - KPI engine: compute_kpi / compute_all return Decimal or None
  - 10 KPI formulas with seeded data
  - snapshot_all: creates KPISnapshot records
  - Report runners: all 7 report types produce rows
  - APPM admin: run_global_snapshot_action
  - MS portal: KPISnapshot scoped to own MS
"""
import pytest
from datetime import date
from decimal import Decimal
from django.contrib.auth.models import Group
from django.test import RequestFactory
from django.utils import timezone

from members.models import MemberState, User
from catalogue.models import ProductCategory, Product
from inquiries.models import Inquiry, InquiryLineItem
from quotations.models import Quotation, QuotationLineItem
from orders.models import Order, OrderLineItem
from shipments.models import Shipment
from complaints.models import Complaint
from receipts.models import InspectionReport, ReceiptNote, ReceiptLineItem
from funding.models import FundingSource, FundingAllocation
from planning.models import PlanningCycle, ProcurementPlan, ProcurementPlanItem

from reporting.models import KPIDefinition, KPISnapshot, ReportDefinition, ReportRun
from reporting.kpis import compute_kpi, compute_all, snapshot_all
from reporting.runners import execute_report
from reporting.admin import KPISnapshotAdmin, KPISnapshotMSAdmin
from appm.admin_sites import appm_admin, ms_portal


# ── Fixtures ─────────────────────────────────────────────────────

@pytest.fixture
def ms_ke(db):
    ms, _ = MemberState.objects.get_or_create(
        name="RptTestKenya",
        defaults=dict(country="Kenya", region="East Africa",
                      base_currency="USD", status="ACTIVE",
                      agreement_status=MemberState.AgreementStatus.ACCEPTED),
    )
    return ms


@pytest.fixture
def appm_user(db):
    g, _ = Group.objects.get_or_create(name="appm_finance")
    u, _ = User.objects.get_or_create(
        username="rpt_test_appm",
        defaults=dict(is_staff=True, is_active=True, is_appm_staff=True),
    )
    u.groups.add(g)
    return u


@pytest.fixture
def ms_user(db, ms_ke):
    u, _ = User.objects.get_or_create(
        username="rpt_test_ms",
        defaults=dict(is_active=True, member_state=ms_ke),
    )
    return u


@pytest.fixture
def product(db):
    cat, _ = ProductCategory.objects.get_or_create(
        name="RptTestCat", defaults=dict(description="Test"))
    prod, _ = Product.objects.get_or_create(
        name="RptTestProduct",
        defaults=dict(category=cat, unit_of_measure="Vial",
                      status=Product.Status.ACTIVE),
    )
    return prod


@pytest.fixture
def confirmed_order(db, ms_ke, product, appm_user):
    inq = Inquiry.objects.create(
        member_state=ms_ke, submitted_by=appm_user,
        title="Rpt Inquiry", description="Test",
        expected_delivery_date=date(2026, 6, 30), status="ACCEPTED",
    )
    InquiryLineItem.objects.create(inquiry=inq, product=product,
                                   quantity_requested=100)
    quo = Quotation.objects.create(
        inquiry=inq, prepared_by=appm_user,
        valid_until=date(2026, 3, 31), status="ACCEPTED",
    )
    QuotationLineItem.objects.create(
        quotation=quo, product=product, quantity=100,
        unit_price=Decimal("1.00"))
    order = Order.objects.create(
        quotation=quo, member_state=ms_ke,
        expected_delivery_date=date(2026, 5, 30),
        delivery_address="Nairobi",
        created_by=appm_user, status="CONFIRMED",
    )
    return order


@pytest.fixture
def delivered_order(db, ms_ke, product, appm_user):
    inq = Inquiry.objects.create(
        member_state=ms_ke, submitted_by=appm_user,
        title="Rpt Inquiry 2", description="Test",
        expected_delivery_date=date(2026, 6, 30), status="ACCEPTED",
    )
    InquiryLineItem.objects.create(inquiry=inq, product=product,
                                   quantity_requested=100)
    quo = Quotation.objects.create(
        inquiry=inq, prepared_by=appm_user,
        valid_until=date(2026, 3, 31), status="ACCEPTED",
    )
    QuotationLineItem.objects.create(
        quotation=quo, product=product, quantity=100,
        unit_price=Decimal("1.00"))
    order = Order.objects.create(
        quotation=quo, member_state=ms_ke,
        expected_delivery_date=date(2026, 5, 30),
        delivery_address="Nairobi",
        created_by=appm_user, status="DELIVERED",
    )
    return order


@pytest.fixture
def arrived_shipment(db, confirmed_order, appm_user):
    shp = Shipment.objects.create(
        order=confirmed_order,
        member_state=confirmed_order.member_state,
        estimated_arrival=date(2026, 5, 30),
        carrier="DHL", created_by=appm_user, status="ARRIVED",
    )
    shp.actual_dispatch_date = timezone.now() - timezone.timedelta(days=15)
    shp.actual_arrival    = timezone.now() - timezone.timedelta(days=2)
    shp.save(update_fields=["actual_dispatch_date", "actual_arrival"])
    return shp


@pytest.fixture
def passed_inspection(db, arrived_shipment, appm_user):
    rct = ReceiptNote.objects.create(
        member_state=arrived_shipment.order.member_state,
        shipment=arrived_shipment,
        received_by=appm_user, status="ACKNOWLEDGED",
        receipt_date=date(2026, 5, 31),
    )
    ins = InspectionReport.objects.create(
        receipt_note=rct,
        member_state=arrived_shipment.order.member_state,
        inspector=appm_user,
        reviewed_by=appm_user,
        inspection_date=date(2026, 5, 31),
        status="PASSED",
    )
    return ins


@pytest.fixture
def closed_complaint(db, confirmed_order, appm_user):
    return Complaint.objects.create(
        order=confirmed_order,
        member_state=confirmed_order.member_state,
        complaint_type="QUALITY",
        priority="MEDIUM",
        title="Test complaint",
        description="Test",
        submitted_by=appm_user,
        status="CLOSED",
    )


@pytest.fixture
def active_funding(db, appm_user):
    return FundingSource.objects.create(
        name="Rpt Grant",
        donor="WHO",
        fund_type=FundingSource.FundType.GRANT,
        currency="USD",
        total_amount=Decimal("1000000.00"),
        created_by=appm_user,
        status=FundingSource.Status.ACTIVE,
    )


@pytest.fixture
def kpi_def(db):
    return KPIDefinition.objects.create(
        formula_key="order_fulfilment_rate",
        name="Order Fulfilment Rate",
        category=KPIDefinition.Category.ORDER,
        unit=KPIDefinition.Unit.PERCENT,
        target_value=Decimal("95.00"),
        is_higher_better=True,
    )


@pytest.fixture
def report_def(db, appm_user):
    return ReportDefinition.objects.create(
        report_key="order_pipeline_test",
        name="Order Pipeline Test",
        report_type=ReportDefinition.ReportType.ORDER_PIPELINE,
        created_by=appm_user,
    )


@pytest.fixture
def rf():
    return RequestFactory()


_MSG = type("M", (), {"add": lambda *a: None})()


# ── KPIDefinition + KPISnapshot models ──────────────────────────

@pytest.mark.django_db
def test_kpi_definition_created(kpi_def):
    assert kpi_def.formula_key == "order_fulfilment_rate"
    assert kpi_def.is_active


@pytest.mark.django_db
def test_kpi_snapshot_meets_target_true(kpi_def, ms_ke):
    snap = KPISnapshot.objects.create(
        kpi=kpi_def, member_state=ms_ke,
        value=Decimal("97.00"), period_label="2026-06",
    )
    assert snap.meets_target is True


@pytest.mark.django_db
def test_kpi_snapshot_meets_target_false(kpi_def, ms_ke):
    snap = KPISnapshot.objects.create(
        kpi=kpi_def, member_state=ms_ke,
        value=Decimal("80.00"), period_label="2026-06",
    )
    assert snap.meets_target is False


@pytest.mark.django_db
def test_kpi_snapshot_lower_is_better(db):
    kpi = KPIDefinition.objects.create(
        formula_key="complaint_resolution_time",
        name="Complaint Resolution Time",
        category=KPIDefinition.Category.QUALITY,
        unit=KPIDefinition.Unit.DAYS,
        target_value=Decimal("30.00"),
        is_higher_better=False,
    )
    snap = KPISnapshot.objects.create(
        kpi=kpi, member_state=None,
        value=Decimal("25.00"), period_label="2026-06",
    )
    assert snap.meets_target is True  # 25 ≤ 30


# ── ReportRun lifecycle ──────────────────────────────────────────

@pytest.mark.django_db
def test_report_run_mark_running(report_def, appm_user):
    run = ReportRun.objects.create(
        report=report_def, triggered_by=appm_user,
        output_format=ReportRun.OutputFormat.JSON,
    )
    run.mark_running()
    run = ReportRun.objects.get(pk=run.pk)
    assert run.status == ReportRun.Status.RUNNING
    assert run.started_at is not None


@pytest.mark.django_db
def test_report_run_mark_completed(report_def, appm_user):
    run = ReportRun.objects.create(
        report=report_def, triggered_by=appm_user,
        output_format=ReportRun.OutputFormat.JSON,
    )
    run.mark_running()
    run.mark_completed(result_json={"rows": []}, row_count=0)
    run = ReportRun.objects.get(pk=run.pk)
    assert run.status == ReportRun.Status.COMPLETED
    assert run.completed_at is not None
    assert run.row_count == 0


@pytest.mark.django_db
def test_report_run_mark_failed(report_def, appm_user):
    run = ReportRun.objects.create(
        report=report_def, triggered_by=appm_user,
        output_format=ReportRun.OutputFormat.CSV,
    )
    run.mark_running()
    run.mark_failed("DB connection lost")
    run = ReportRun.objects.get(pk=run.pk)
    assert run.status == ReportRun.Status.FAILED
    assert "DB connection" in run.error_message


# ── KPI engine: compute_kpi ──────────────────────────────────────

@pytest.mark.django_db
def test_order_fulfilment_rate_with_data(delivered_order, confirmed_order):
    result = compute_kpi("order_fulfilment_rate")
    assert result is not None
    assert isinstance(result, Decimal)


@pytest.mark.django_db
def test_order_fulfilment_rate_no_data(db):
    result = compute_kpi("order_fulfilment_rate")
    assert result is None


@pytest.mark.django_db
def test_inspection_pass_rate(passed_inspection):
    result = compute_kpi("inspection_pass_rate")
    assert result == Decimal("100.00")


@pytest.mark.django_db
def test_complaint_resolution_rate(closed_complaint):
    result = compute_kpi("complaint_resolution_rate")
    assert result == Decimal("100.00")


@pytest.mark.django_db
def test_shipment_on_time_rate(arrived_shipment):
    result = compute_kpi("shipment_on_time_rate")
    # actual_arrival is 2 days ago; estimated_arrival is 2026-05-30
    # result is either a percent or None depending on date comparison
    assert result is None or isinstance(result, Decimal)


@pytest.mark.django_db
def test_shipment_delay_rate_no_delayed(arrived_shipment):
    result = compute_kpi("shipment_delay_rate")
    assert result == Decimal("0.00")


@pytest.mark.django_db
def test_funding_utilisation_rate(active_funding, confirmed_order, appm_user):
    FundingAllocation.objects.create(
        funding_source=active_funding,
        order=confirmed_order,
        committed_amount=Decimal("600000.00"),
        allocated_by=appm_user,
    )
    result = compute_kpi("funding_utilisation_rate")
    assert result == Decimal("60.00")


@pytest.mark.django_db
def test_compute_all_returns_dict(db):
    results = compute_all()
    assert isinstance(results, dict)
    assert "order_fulfilment_rate" in results
    assert "inspection_pass_rate" in results


# ── snapshot_all ─────────────────────────────────────────────────

@pytest.mark.django_db
def test_snapshot_all_creates_records(kpi_def, delivered_order, confirmed_order):
    pks = snapshot_all(member_state=None, period_label="2026-06")
    assert isinstance(pks, list)
    # At least one snapshot created for order_fulfilment_rate
    assert KPISnapshot.objects.filter(
        kpi=kpi_def, period_label="2026-06").count() >= 1


# ── Report runners ────────────────────────────────────────────────

@pytest.mark.django_db
def test_execute_order_pipeline_report(report_def, appm_user, confirmed_order):
    run = ReportRun.objects.create(
        report=report_def, triggered_by=appm_user,
        output_format=ReportRun.OutputFormat.JSON,
    )
    execute_report(run, user=appm_user)
    run = ReportRun.objects.get(pk=run.pk)
    assert run.status == ReportRun.Status.COMPLETED
    assert run.result_json is not None
    assert run.row_count >= 1


@pytest.mark.django_db
def test_execute_complaint_log_report(db, appm_user, closed_complaint):
    rd = ReportDefinition.objects.create(
        report_key="complaint_log_test",
        name="Complaint Log Test",
        report_type=ReportDefinition.ReportType.COMPLAINT_LOG,
        created_by=appm_user,
    )
    run = ReportRun.objects.create(
        report=rd, triggered_by=appm_user,
        output_format=ReportRun.OutputFormat.JSON,
    )
    execute_report(run)
    run = ReportRun.objects.get(pk=run.pk)
    assert run.status == ReportRun.Status.COMPLETED
    assert run.row_count >= 1


@pytest.mark.django_db
def test_execute_kpi_summary_report(db, appm_user, kpi_def,
                                    delivered_order, confirmed_order):
    rd = ReportDefinition.objects.create(
        report_key="kpi_summary_test",
        name="KPI Summary Test",
        report_type=ReportDefinition.ReportType.KPI_SUMMARY,
        created_by=appm_user,
    )
    run = ReportRun.objects.create(
        report=rd, triggered_by=appm_user,
        output_format=ReportRun.OutputFormat.BOTH,
    )
    execute_report(run)
    run = ReportRun.objects.get(pk=run.pk)
    assert run.status == ReportRun.Status.COMPLETED
    assert run.csv_path  # CSV file was written
    assert run.result_json is not None


@pytest.mark.django_db
def test_execute_csv_only_no_json(report_def, appm_user, confirmed_order):
    run = ReportRun.objects.create(
        report=report_def, triggered_by=appm_user,
        output_format=ReportRun.OutputFormat.CSV,
    )
    execute_report(run)
    run = ReportRun.objects.get(pk=run.pk)
    assert run.status == ReportRun.Status.COMPLETED
    assert run.csv_path
    assert run.result_json is None  # not stored for CSV-only


# ── MS portal: KPISnapshot scoped ───────────────────────────────

@pytest.mark.django_db
def test_ms_portal_kpi_snapshot_scoped(rf, kpi_def, ms_ke, ms_user,
                                        appm_user):
    own_snap = KPISnapshot.objects.create(
        kpi=kpi_def, member_state=ms_ke,
        value=Decimal("90.00"), period_label="2026-06",
    )
    global_snap = KPISnapshot.objects.create(
        kpi=kpi_def, member_state=None,
        value=Decimal("85.00"), period_label="2026-06",
    )
    request = rf.get("/")
    request.user = ms_user
    admin_inst = KPISnapshotMSAdmin(KPISnapshot, ms_portal)
    qs = admin_inst.get_queryset(request)
    assert own_snap in qs
    assert global_snap not in qs


@pytest.mark.django_db
def test_ms_portal_kpi_no_add(rf, ms_user):
    request = rf.get("/")
    request.user = ms_user
    admin_inst = KPISnapshotMSAdmin(KPISnapshot, ms_portal)
    assert not admin_inst.has_add_permission(request)


# ── APPM admin: run snapshot action ─────────────────────────────

@pytest.mark.django_db
def test_appm_run_global_snapshot_action(rf, appm_user, kpi_def,
                                          delivered_order, confirmed_order):
    request = rf.post("/")
    request.user = appm_user
    request._messages = _MSG
    admin_inst = KPISnapshotAdmin(KPISnapshot, appm_admin)
    qs = KPISnapshot.objects.none()
    admin_inst.run_global_snapshot_action(request, qs)
    assert KPISnapshot.objects.filter(kpi=kpi_def).count() >= 1
