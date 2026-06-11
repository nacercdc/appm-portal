"""
api/urls.py
-----------
Sprint 10 — DRF router + auth endpoints.

Mount at /api/v1/ in appm/urls.py.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    ObtainTokenView, RevokeTokenView, MeView,
    ProductViewSet,
    InquiryViewSet,
    QuotationViewSet,
    OrderViewSet,
    ShipmentViewSet,
    ReceiptNoteViewSet,
    InspectionReportViewSet,
    ComplaintViewSet,
    NotificationViewSet,
    DocumentViewSet,
    PlanningCycleViewSet,
    ProcurementPlanViewSet,
    KPISnapshotViewSet,
    ReportDefinitionViewSet,
    ReportRunViewSet,
    WorkflowTaskViewSet,
    FundingSourceViewSet,
)

router = DefaultRouter()

# ── MS portal endpoints ───────────────────────────────────────────────────────
router.register(r"products",       ProductViewSet,          basename="product")
router.register(r"inquiries",      InquiryViewSet,          basename="inquiry")
router.register(r"quotations",     QuotationViewSet,        basename="quotation")
router.register(r"orders",         OrderViewSet,            basename="order")
router.register(r"shipments",      ShipmentViewSet,         basename="shipment")
router.register(r"receipts",       ReceiptNoteViewSet,      basename="receipt")
router.register(r"inspections",    InspectionReportViewSet, basename="inspection")
router.register(r"complaints",     ComplaintViewSet,        basename="complaint")
router.register(r"notifications",  NotificationViewSet,     basename="notification")
router.register(r"documents",      DocumentViewSet,         basename="document")
router.register(r"plans",          ProcurementPlanViewSet,  basename="plan")
router.register(r"cycles",         PlanningCycleViewSet,    basename="cycle")
router.register(r"kpis",           KPISnapshotViewSet,      basename="kpi")
router.register(r"report-defs",    ReportDefinitionViewSet, basename="reportdef")
router.register(r"report-runs",    ReportRunViewSet,        basename="reportrun")

# ── APPM-only endpoints ───────────────────────────────────────────────────────
router.register(r"admin/workflow-tasks", WorkflowTaskViewSet,  basename="workflowtask")
router.register(r"admin/funding",        FundingSourceViewSet, basename="funding")

urlpatterns = [
    # Auth
    path("auth/token/",        ObtainTokenView.as_view(),  name="api-token-obtain"),
    path("auth/token/revoke/", RevokeTokenView.as_view(),  name="api-token-revoke"),
    path("me/",                MeView.as_view(),           name="api-me"),
    # Router-generated endpoints
    path("", include(router.urls)),
]
