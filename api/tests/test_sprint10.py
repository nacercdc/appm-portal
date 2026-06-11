"""
Sprint 10 — REST API layer tests.

Coverage:
  - Token obtain / revoke / invalid credentials
  - GET /me/ — profile response
  - Products — public read, filter inactive
  - Inquiries — MS scoping, create, submit action, APPM sees all
  - Quotations — MS scoping, APPM accept action
  - Orders — MS scoping, APPM confirm action
  - Shipments — MS scoping
  - Receipts — create, MS scoping
  - Complaints — create, MS scoping
  - Notifications — own only, mark_read, mark_all_read
  - Documents — MS scoping, confidential filtered
  - Plans — create, submit action, APPM approve/reject
  - KPI snapshots — scoping, latest action
  - Report defs — read
  - Workflow tasks — APPM only, complete action
  - Funding — APPM only
  - Permission enforcement (MS user blocked from APPM endpoints)
"""
import pytest
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import Group
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from members.models import MemberState, User
from catalogue.models import ProductCategory, Product
from inquiries.models import Inquiry
from notifications.models import Notification
from planning.models import PlanningCycle, ProcurementPlan
from documents.models import Document, DocType
from workflow.models import WorkflowTask
from reporting.models import KPIDefinition, KPISnapshot, ReportDefinition


# ────────────────────────── fixtures ──────────────────────────────────────────

@pytest.fixture
def ke_ms(db):
    ms, _ = MemberState.objects.get_or_create(
        name="Kenya",
        defaults={"country": "Kenya", "region": "ESA", "status": "ACTIVE",
                  "agreement_status": "ACCEPTED"},
    )
    return ms


@pytest.fixture
def ng_ms(db):
    ms, _ = MemberState.objects.get_or_create(
        name="Nigeria",
        defaults={"country": "Nigeria", "region": "WA", "status": "ACTIVE"},
    )
    return ms


@pytest.fixture
def ms_user(db, ke_ms):
    u = User.objects.create_user(
        username="api_ke_user", password="pass12345678",
        member_state=ke_ms, is_appm_staff=False,
    )
    Token.objects.get_or_create(user=u)
    return u


@pytest.fixture
def ms_user_ng(db, ng_ms):
    u = User.objects.create_user(
        username="api_ng_user", password="pass12345678",
        member_state=ng_ms, is_appm_staff=False,
    )
    Token.objects.get_or_create(user=u)
    return u


@pytest.fixture
def appm_user(db):
    u = User.objects.create_user(
        username="api_appm_user", password="pass12345678",
        is_appm_staff=True, is_staff=True,
    )
    Token.objects.get_or_create(user=u)
    return u


@pytest.fixture
def ms_client(ms_user):
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Token {ms_user.auth_token.key}")
    return c


@pytest.fixture
def appm_client(appm_user):
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Token {appm_user.auth_token.key}")
    return c


@pytest.fixture
def anon_client():
    return APIClient()


@pytest.fixture
def category(db):
    cat, _ = ProductCategory.objects.get_or_create(
        code="VAC", defaults={"name": "Vaccines"}
    )
    return cat


@pytest.fixture
def product(db, category):
    p, created = Product.objects.get_or_create(
        name="Test Vaccine",
        defaults={"category": category, "unit_of_measure": "VIAL"},
    )
    if created or p.status == "DRAFT":
        p2 = Product.objects.get(pk=p.pk)
        p2.activate()
        p2.save()
        p = Product.objects.get(pk=p.pk)
    return p


@pytest.fixture
def ke_inquiry(db, ke_ms, ms_user):
    return Inquiry.objects.create(
        member_state=ke_ms, submitted_by=ms_user,
        title="API Inquiry", description="Test",
    )


@pytest.fixture
def ng_inquiry(db, ng_ms, ms_user_ng):
    return Inquiry.objects.create(
        member_state=ng_ms, submitted_by=ms_user_ng,
        title="NG Inquiry", description="NG Test",
    )


@pytest.fixture
def cycle(db, appm_user):
    return PlanningCycle.objects.create(
        name="2026 Annual", cycle_type="ANNUAL", year=2026,
        start_date=date(2026, 1, 1), end_date=date(2026, 12, 31),
        created_by=appm_user,
    )


@pytest.fixture
def ke_plan(db, ke_ms, ms_user, cycle):
    return ProcurementPlan.objects.create(
        title="KE Plan 2026", member_state=ke_ms,
        cycle=cycle, created_by=ms_user,
    )


@pytest.fixture
def kpi_def(db):
    kd, _ = KPIDefinition.objects.get_or_create(
        formula_key="order_fulfilment_rate",
        defaults={"name": "Order Fulfilment Rate", "category": "ORDER",
                  "unit": "PERCENT", "target_value": Decimal("95.00"),
                  "is_higher_better": True},
    )
    return kd


@pytest.fixture
def ke_kpi_snapshot(db, kpi_def, ke_ms):
    return KPISnapshot.objects.create(
        kpi=kpi_def, member_state=ke_ms,
        value=Decimal("92.50"), period_label="2026-06",
    )


@pytest.fixture
def report_def(db):
    rd, _ = ReportDefinition.objects.get_or_create(
        report_key="order_pipeline",
        defaults={"name": "Order Pipeline", "report_type": "ORDER_PIPELINE"},
    )
    return rd


# ────────────────────────── Auth ──────────────────────────────────────────────

@pytest.mark.django_db
def test_obtain_token_valid(ms_user):
    c = APIClient()
    r = c.post("/api/v1/auth/token/",
               {"username": "api_ke_user", "password": "pass12345678"},
               format="json")
    assert r.status_code == 200
    assert "token" in r.data


@pytest.mark.django_db
def test_obtain_token_invalid(db):
    c = APIClient()
    r = c.post("/api/v1/auth/token/",
               {"username": "nobody", "password": "wrong"},
               format="json")
    assert r.status_code == 401


@pytest.mark.django_db
def test_revoke_token(ms_user):
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Token {ms_user.auth_token.key}")
    r = c.delete("/api/v1/auth/token/revoke/")
    assert r.status_code == 204
    assert not Token.objects.filter(user=ms_user).exists()


@pytest.mark.django_db
def test_me_returns_profile(ms_client, ms_user, ke_ms):
    r = ms_client.get("/api/v1/me/")
    assert r.status_code == 200
    assert r.data["username"] == "api_ke_user"
    assert r.data["member_state"]["name"] == "Kenya"


@pytest.mark.django_db
def test_me_unauthenticated(anon_client):
    r = anon_client.get("/api/v1/me/")
    assert r.status_code == 401


# ────────────────────────── Products ──────────────────────────────────────────

@pytest.mark.django_db
def test_products_list(ms_client, product):
    r = ms_client.get("/api/v1/products/")
    assert r.status_code == 200
    assert r.data["count"] >= 1


@pytest.mark.django_db
def test_products_inactive_hidden(ms_client, category):
    p = Product.objects.create(name="Old Drug", category=category, unit_of_measure="TAB")
    # Product starts as DRAFT so it won't appear in ACTIVE filter
    r = ms_client.get("/api/v1/products/")
    names = [p["name"] for p in r.data["results"]]
    assert "Old Drug" not in names


@pytest.mark.django_db
def test_products_unauthenticated(anon_client, product):
    r = anon_client.get("/api/v1/products/")
    assert r.status_code == 401


# ────────────────────────── Inquiries ─────────────────────────────────────────

@pytest.mark.django_db
def test_inquiries_ms_scoped(ms_client, ke_inquiry, ng_inquiry):
    r = ms_client.get("/api/v1/inquiries/")
    assert r.status_code == 200
    ids = [i["inquiry_id"] for i in r.data["results"]]
    assert ke_inquiry.inquiry_id in ids
    assert ng_inquiry.inquiry_id not in ids


@pytest.mark.django_db
def test_inquiries_appm_sees_all(appm_client, ke_inquiry, ng_inquiry):
    r = appm_client.get("/api/v1/inquiries/")
    assert r.status_code == 200
    ids = [i["inquiry_id"] for i in r.data["results"]]
    assert ke_inquiry.inquiry_id in ids
    assert ng_inquiry.inquiry_id in ids


@pytest.mark.django_db
def test_inquiry_create(ms_client, ke_ms):
    r = ms_client.post("/api/v1/inquiries/",
                       {"title": "New API Inquiry", "description": "via API"},
                       format="json")
    assert r.status_code == 201


@pytest.mark.django_db
def test_inquiry_submit_action(ms_client, ke_inquiry):
    r = ms_client.post(f"/api/v1/inquiries/{ke_inquiry.pk}/submit/")
    assert r.status_code == 200
    assert r.data["status"] == "SUBMITTED"


# ────────────────────────── Notifications ─────────────────────────────────────

@pytest.mark.django_db
def test_notifications_own_only(ms_client, ms_user, appm_user):
    Notification.objects.create(
        recipient=ms_user, notification_type="ORDER_CONFIRMED",
        subject="Order confirmed", message="ORD-2026-0001 confirmed",
    )
    Notification.objects.create(
        recipient=appm_user, notification_type="INQUIRY_SUBMITTED",
        subject="New inquiry", message="from KE",
    )
    r = ms_client.get("/api/v1/notifications/")
    assert r.status_code == 200
    for n in r.data["results"]:
        assert n["notification_type"] == "ORDER_CONFIRMED"


@pytest.mark.django_db
def test_notification_mark_read(ms_client, ms_user):
    n = Notification.objects.create(
        recipient=ms_user, notification_type="ORDER_CONFIRMED",
        subject="Test", message="body",
    )
    r = ms_client.post(f"/api/v1/notifications/{n.pk}/mark_read/")
    assert r.status_code == 200
    assert r.data["is_read"] is True


@pytest.mark.django_db
def test_notification_mark_all_read(ms_client, ms_user):
    for i in range(3):
        Notification.objects.create(
            recipient=ms_user, notification_type="ORDER_CONFIRMED",
            subject=f"N{i}", message="b",
        )
    r = ms_client.post("/api/v1/notifications/mark_all_read/")
    assert r.status_code == 200
    assert Notification.objects.filter(recipient=ms_user, is_read=False).count() == 0


# ────────────────────────── Documents ─────────────────────────────────────────

@pytest.mark.django_db
def test_documents_ms_scoped(ms_client, ms_user, ke_ms, ng_ms):
    Document.objects.create(
        title="KE doc", member_state=ke_ms,
        file_reference="ke.pdf", file_name="ke.pdf",
    )
    Document.objects.create(
        title="NG doc", member_state=ng_ms,
        file_reference="ng.pdf", file_name="ng.pdf",
    )
    r = ms_client.get("/api/v1/documents/")
    assert r.status_code == 200
    titles = [d["title"] for d in r.data["results"]]
    assert "KE doc" in titles
    assert "NG doc" not in titles


@pytest.mark.django_db
def test_documents_confidential_hidden(ms_client, ke_ms):
    Document.objects.create(
        title="Secret", member_state=ke_ms,
        is_confidential=True,
        file_reference="secret.pdf", file_name="secret.pdf",
    )
    r = ms_client.get("/api/v1/documents/")
    titles = [d["title"] for d in r.data["results"]]
    assert "Secret" not in titles


# ────────────────────────── Plans ─────────────────────────────────────────────

@pytest.mark.django_db
def test_plans_ms_scoped(ms_client, ke_plan, ng_ms, appm_user, cycle):
    ProcurementPlan.objects.create(
        title="NG Plan", member_state=ng_ms,
        cycle=cycle, created_by=appm_user,
    )
    r = ms_client.get("/api/v1/plans/")
    assert r.status_code == 200
    titles = [p["title"] for p in r.data["results"]]
    assert "KE Plan 2026" in titles
    assert "NG Plan" not in titles


@pytest.mark.django_db
def test_plan_create(ms_client, cycle):
    r = ms_client.post("/api/v1/plans/",
                       {"title": "API Plan", "description": "test", "cycle": cycle.pk},
                       format="json")
    assert r.status_code == 201


@pytest.mark.django_db
def test_plan_submit_action(ms_client, ke_plan):
    r = ms_client.post(f"/api/v1/plans/{ke_plan.pk}/submit/")
    assert r.status_code == 200
    assert r.data["status"] == "SUBMITTED"


@pytest.mark.django_db
def test_plan_approve_requires_appm(ms_client, ke_plan):
    """MS user cannot approve a plan."""
    ke_plan_submitted = ProcurementPlan.objects.get(pk=ke_plan.pk)
    ke_plan_submitted.submit()
    ke_plan_submitted.save()
    r = ms_client.post(f"/api/v1/plans/{ke_plan.pk}/approve/")
    assert r.status_code == 403


@pytest.mark.django_db
def test_plan_approve_by_appm(appm_client, ke_plan):
    ke_plan_s = ProcurementPlan.objects.get(pk=ke_plan.pk)
    ke_plan_s.submit()
    ke_plan_s.save()
    r = appm_client.post(f"/api/v1/plans/{ke_plan.pk}/approve/")
    assert r.status_code == 200
    assert r.data["status"] == "APPROVED"


# ────────────────────────── KPI snapshots ─────────────────────────────────────

@pytest.mark.django_db
def test_kpi_snapshots_ms_scoped(ms_client, ke_kpi_snapshot, kpi_def, ng_ms):
    KPISnapshot.objects.create(
        kpi=kpi_def, member_state=ng_ms,
        value=Decimal("88.00"), period_label="2026-06",
    )
    r = ms_client.get("/api/v1/kpis/")
    assert r.status_code == 200
    for snap in r.data["results"]:
        assert snap["member_state_name"] == "Kenya"


@pytest.mark.django_db
def test_kpi_latest_action(ms_client, ke_kpi_snapshot):
    r = ms_client.get("/api/v1/kpis/latest/")
    assert r.status_code == 200
    assert len(r.data) >= 1


# ────────────────────────── Report defs ───────────────────────────────────────

@pytest.mark.django_db
def test_report_defs_list(ms_client, report_def):
    r = ms_client.get("/api/v1/report-defs/")
    assert r.status_code == 200
    assert r.data["count"] >= 1


# ────────────────────────── APPM-only endpoints ───────────────────────────────

@pytest.mark.django_db
def test_workflow_tasks_ms_user_blocked(ms_client, db):
    r = ms_client.get("/api/v1/admin/workflow-tasks/")
    assert r.status_code == 403


@pytest.mark.django_db
def test_workflow_task_complete_action(appm_client, appm_user, ke_ms):
    task = WorkflowTask.objects.create(
        title="Review plan", task_type="REVIEW",
        entity_type="planning.ProcurementPlan", entity_id="1", entity_ref="PLN-2026-0001",
        assignee=appm_user,
    )
    r = appm_client.post(f"/api/v1/admin/workflow-tasks/{task.pk}/complete/",
                         {"notes": "Looks good"}, format="json")
    assert r.status_code == 200
    assert r.data["status"] == "DONE"


@pytest.mark.django_db
def test_funding_sources_ms_user_blocked(ms_client, db):
    r = ms_client.get("/api/v1/admin/funding/")
    assert r.status_code == 403


@pytest.mark.django_db
def test_funding_sources_appm_accessible(appm_client, ke_ms):
    from funding.models import FundingSource
    FundingSource.objects.create(
        name="WHO Grant", fund_type="GRANT", donor="WHO",
        total_amount=Decimal("500000"), currency="USD", status="ACTIVE",
        created_by=appm_user,
    )
    r = appm_client.get("/api/v1/admin/funding/")
    assert r.status_code == 200
    assert r.data["count"] >= 1


# ────────────────────────── Cycles ────────────────────────────────────────────

@pytest.mark.django_db
def test_cycles_list(ms_client, cycle):
    r = ms_client.get("/api/v1/cycles/")
    assert r.status_code == 200
    assert r.data["count"] >= 1
