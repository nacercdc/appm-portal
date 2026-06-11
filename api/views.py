"""
api/views.py
------------
Sprint 10 — all DRF ViewSets for the APPM REST API.

URL prefix: /api/v1/
Scoping rules:
  - MS users  → see only their own member_state's data
  - APPM staff → see everything (admin/ prefix routes)
"""
from django.contrib.auth import authenticate
from rest_framework import status, viewsets
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .permissions import IsAPPMStaff, IsMSUser, IsAPPMStaffOrMSUser
from .serializers import (
    UserProfileSerializer,
    ProductSerializer,
    InquirySerializer, InquiryCreateSerializer,
    QuotationSerializer,
    OrderSerializer,
    ShipmentSerializer,
    ReceiptNoteSerializer, ReceiptNoteCreateSerializer, InspectionReportSerializer,
    ComplaintSerializer, ComplaintCreateSerializer,
    NotificationSerializer,
    FundingSourceSerializer,
    PlanningCycleSerializer, ProcurementPlanSerializer, ProcurementPlanCreateSerializer,
    DocumentSerializer,
    WorkflowTaskSerializer,
    KPISnapshotSerializer,
    ReportDefinitionSerializer, ReportRunSerializer,
)


AUTH = [TokenAuthentication, SessionAuthentication]


# ── Auth endpoints ────────────────────────────────────────────────────────────

class ObtainTokenView(APIView):
    """POST /api/v1/auth/token/  →  obtain or create a DRF auth token."""
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        username = request.data.get("username", "")
        password = request.data.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is None:
            return Response(
                {"detail": "Invalid credentials."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "user_id": user.pk, "username": user.username})


class RevokeTokenView(APIView):
    """DELETE /api/v1/auth/token/  →  revoke (logout)."""
    authentication_classes = AUTH
    permission_classes = [IsAuthenticated]

    def delete(self, request):
        request.user.auth_token.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """GET /api/v1/me/  →  current user profile."""
    authentication_classes = AUTH
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserProfileSerializer(request.user).data)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _ms(request):
    """Return the member_state of the authenticated MS user (or None)."""
    return getattr(request.user, "member_state", None)


def _fsm_action(obj_class, pk, transition_name, extra_kwargs=None, save_fields=None):
    """
    Fetch obj by pk, call transition, save, return updated instance.
    Returns (obj, error_response) — one of them is None.
    """
    try:
        obj = obj_class.objects.get(pk=pk)
    except obj_class.DoesNotExist:
        return None, Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
    transition = getattr(obj, transition_name, None)
    if transition is None:
        return None, Response(
            {"detail": f"Transition '{transition_name}' not found."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        if extra_kwargs:
            transition(**extra_kwargs)
        else:
            transition()
    except Exception as exc:
        return None, Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    if save_fields:
        obj.save(update_fields=save_fields + ["updated_at"])
    else:
        obj.save()
    return obj_class.objects.get(pk=pk), None


# ── MS portal ViewSets ────────────────────────────────────────────────────────

class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/v1/products/  — catalogue browse (any authenticated user)."""
    authentication_classes = AUTH
    permission_classes = [IsAPPMStaffOrMSUser]
    serializer_class = ProductSerializer

    def get_queryset(self):
        from catalogue.models import Product
        return Product.objects.filter(status="ACTIVE").select_related("category")


class InquiryViewSet(viewsets.ModelViewSet):
    """
    /api/v1/inquiries/
    MS users: own MS only. APPM staff: all.
    Custom actions: submit, accept, reject.
    """
    authentication_classes = AUTH
    permission_classes = [IsAPPMStaffOrMSUser]

    def get_serializer_class(self):
        if self.action == "create":
            return InquiryCreateSerializer
        return InquirySerializer

    def get_queryset(self):
        from inquiries.models import Inquiry
        user = self.request.user
        if getattr(user, "is_appm_staff", False):
            return Inquiry.objects.all().prefetch_related("line_items")
        ms = _ms(self.request)
        if ms:
            return Inquiry.objects.filter(member_state=ms).prefetch_related("line_items")
        return Inquiry.objects.none()

    def perform_create(self, serializer):
        ms = _ms(self.request)
        serializer.save(member_state=ms, submitted_by=self.request.user)

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        from inquiries.models import Inquiry
        obj, err = _fsm_action(Inquiry, pk, "submit")
        if err:
            return err
        return Response(InquirySerializer(obj).data)

    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        from inquiries.models import Inquiry
        obj, err = _fsm_action(Inquiry, pk, "accept")
        if err:
            return err
        return Response(InquirySerializer(obj).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        from inquiries.models import Inquiry
        reason = request.data.get("reason", "")
        obj, err = _fsm_action(Inquiry, pk, "reject", extra_kwargs={"reason": reason})
        if err:
            return err
        return Response(InquirySerializer(obj).data)


class QuotationViewSet(viewsets.ReadOnlyModelViewSet):
    """
    /api/v1/quotations/
    MS: own MS. APPM: all.
    Custom actions: accept (MS), issue (APPM).
    """
    authentication_classes = AUTH
    permission_classes = [IsAPPMStaffOrMSUser]
    serializer_class = QuotationSerializer

    def get_queryset(self):
        from quotations.models import Quotation
        user = self.request.user
        if getattr(user, "is_appm_staff", False):
            return Quotation.objects.all().prefetch_related("items")
        ms = _ms(self.request)
        if ms:
            return Quotation.objects.filter(
                inquiry__member_state=ms
            ).prefetch_related("items")
        return Quotation.objects.none()

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsMSUser])
    def accept(self, request, pk=None):
        from quotations.models import Quotation
        obj, err = _fsm_action(Quotation, pk, "accept")
        if err:
            return err
        return Response(QuotationSerializer(obj).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsAPPMStaff])
    def issue(self, request, pk=None):
        from quotations.models import Quotation
        obj, err = _fsm_action(Quotation, pk, "issue")
        if err:
            return err
        return Response(QuotationSerializer(obj).data)


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    """
    /api/v1/orders/
    MS: own MS. APPM: all.
    APPM action: confirm.
    """
    authentication_classes = AUTH
    permission_classes = [IsAPPMStaffOrMSUser]
    serializer_class = OrderSerializer

    def get_queryset(self):
        from orders.models import Order
        user = self.request.user
        if getattr(user, "is_appm_staff", False):
            return Order.objects.all().prefetch_related("items")
        ms = _ms(self.request)
        if ms:
            return Order.objects.filter(member_state=ms).prefetch_related("items")
        return Order.objects.none()

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsAPPMStaff])
    def confirm(self, request, pk=None):
        from orders.models import Order
        obj, err = _fsm_action(Order, pk, "confirm")
        if err:
            return err
        return Response(OrderSerializer(obj).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsAPPMStaff])
    def cancel(self, request, pk=None):
        from orders.models import Order
        reason = request.data.get("reason", "")
        obj, err = _fsm_action(Order, pk, "cancel",
                               extra_kwargs={"reason": reason} if reason else None)
        if err:
            return err
        return Response(OrderSerializer(obj).data)


class ShipmentViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = AUTH
    permission_classes = [IsAPPMStaffOrMSUser]
    serializer_class = ShipmentSerializer

    def get_queryset(self):
        from shipments.models import Shipment
        user = self.request.user
        if getattr(user, "is_appm_staff", False):
            return Shipment.objects.all().select_related("order", "member_state")
        ms = _ms(self.request)
        if ms:
            return Shipment.objects.filter(member_state=ms)
        return Shipment.objects.none()


class ReceiptNoteViewSet(viewsets.ModelViewSet):
    authentication_classes = AUTH
    permission_classes = [IsAPPMStaffOrMSUser]
    http_method_names = ["get", "post", "head", "options"]

    def get_serializer_class(self):
        if self.action == "create":
            return ReceiptNoteCreateSerializer
        return ReceiptNoteSerializer

    def get_queryset(self):
        from receipts.models import ReceiptNote
        user = self.request.user
        if getattr(user, "is_appm_staff", False):
            return ReceiptNote.objects.all()
        ms = _ms(self.request)
        if ms:
            return ReceiptNote.objects.filter(member_state=ms)
        return ReceiptNote.objects.none()

    def perform_create(self, serializer):
        ms = _ms(self.request)
        serializer.save(member_state=ms, received_by=self.request.user)


class InspectionReportViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = AUTH
    permission_classes = [IsAPPMStaffOrMSUser]
    serializer_class = InspectionReportSerializer

    def get_queryset(self):
        from receipts.models import InspectionReport
        user = self.request.user
        if getattr(user, "is_appm_staff", False):
            return InspectionReport.objects.all()
        ms = _ms(self.request)
        if ms:
            return InspectionReport.objects.filter(member_state=ms)
        return InspectionReport.objects.none()


class ComplaintViewSet(viewsets.ModelViewSet):
    authentication_classes = AUTH
    permission_classes = [IsAPPMStaffOrMSUser]
    http_method_names = ["get", "post", "head", "options"]

    def get_serializer_class(self):
        if self.action == "create":
            return ComplaintCreateSerializer
        return ComplaintSerializer

    def get_queryset(self):
        from complaints.models import Complaint
        user = self.request.user
        if getattr(user, "is_appm_staff", False):
            return Complaint.objects.all().prefetch_related("notes")
        ms = _ms(self.request)
        if ms:
            return Complaint.objects.filter(member_state=ms).prefetch_related("notes")
        return Complaint.objects.none()

    def perform_create(self, serializer):
        ms = _ms(self.request)
        serializer.save(member_state=ms, reported_by=self.request.user)


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = AUTH
    permission_classes = [IsAuthenticated]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        from notifications.models import Notification
        return Notification.objects.filter(recipient=self.request.user)

    @action(detail=True, methods=["post"])
    def mark_read(self, request, pk=None):
        from notifications.models import Notification
        try:
            n = Notification.objects.get(pk=pk, recipient=request.user)
        except Notification.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        n.is_read = True
        n.save(update_fields=["is_read"])
        return Response(NotificationSerializer(n).data)

    @action(detail=False, methods=["post"])
    def mark_all_read(self, request):
        from notifications.models import Notification
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        return Response({"detail": "All notifications marked as read."})


class DocumentViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = AUTH
    permission_classes = [IsAPPMStaffOrMSUser]
    serializer_class = DocumentSerializer

    def get_queryset(self):
        from documents.models import Document
        user = self.request.user
        if getattr(user, "is_appm_staff", False):
            return Document.objects.all().prefetch_related("versions")
        ms = _ms(self.request)
        if ms:
            return Document.objects.filter(
                member_state=ms, is_confidential=False
            ).prefetch_related("versions")
        return Document.objects.none()


class PlanningCycleViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = AUTH
    permission_classes = [IsAPPMStaffOrMSUser]
    serializer_class = PlanningCycleSerializer

    def get_queryset(self):
        from planning.models import PlanningCycle
        return PlanningCycle.objects.all()


class ProcurementPlanViewSet(viewsets.ModelViewSet):
    authentication_classes = AUTH
    permission_classes = [IsAPPMStaffOrMSUser]
    http_method_names = ["get", "post", "head", "options"]

    def get_serializer_class(self):
        if self.action == "create":
            return ProcurementPlanCreateSerializer
        return ProcurementPlanSerializer

    def get_queryset(self):
        from planning.models import ProcurementPlan
        user = self.request.user
        if getattr(user, "is_appm_staff", False):
            return ProcurementPlan.objects.all().prefetch_related("items")
        ms = _ms(self.request)
        if ms:
            return ProcurementPlan.objects.filter(
                member_state=ms
            ).prefetch_related("items")
        return ProcurementPlan.objects.none()

    def perform_create(self, serializer):
        ms = _ms(self.request)
        serializer.save(member_state=ms, created_by=self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsMSUser])
    def submit(self, request, pk=None):
        from planning.models import ProcurementPlan
        obj, err = _fsm_action(ProcurementPlan, pk, "submit")
        if err:
            return err
        return Response(ProcurementPlanSerializer(obj).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsAPPMStaff])
    def approve(self, request, pk=None):
        from planning.models import ProcurementPlan
        obj, err = _fsm_action(ProcurementPlan, pk, "approve")
        if err:
            return err
        return Response(ProcurementPlanSerializer(obj).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsAPPMStaff])
    def reject(self, request, pk=None):
        from planning.models import ProcurementPlan
        reason = request.data.get("reason", "")
        obj, err = _fsm_action(ProcurementPlan, pk, "reject",
                               extra_kwargs={"reason": reason})
        if err:
            return err
        return Response(ProcurementPlanSerializer(obj).data)


class KPISnapshotViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = AUTH
    permission_classes = [IsAPPMStaffOrMSUser]
    serializer_class = KPISnapshotSerializer

    def get_queryset(self):
        from reporting.models import KPISnapshot
        user = self.request.user
        if getattr(user, "is_appm_staff", False):
            return KPISnapshot.objects.all().select_related("kpi", "member_state")
        ms = _ms(self.request)
        if ms:
            return KPISnapshot.objects.filter(
                member_state=ms
            ).select_related("kpi", "member_state")
        return KPISnapshot.objects.none()

    @action(detail=False, methods=["get"])
    def latest(self, request):
        """Return the most recent snapshot per KPI for the caller's scope."""
        from reporting.models import KPISnapshot
        qs = self.get_queryset().order_by("kpi_id", "-computed_at")
        seen = set()
        results = []
        for snap in qs:
            if snap.kpi_id not in seen:
                seen.add(snap.kpi_id)
                results.append(snap)
        return Response(KPISnapshotSerializer(results, many=True).data)


class ReportDefinitionViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = AUTH
    permission_classes = [IsAPPMStaffOrMSUser]
    serializer_class = ReportDefinitionSerializer

    def get_queryset(self):
        from reporting.models import ReportDefinition
        return ReportDefinition.objects.filter(is_active=True)


class ReportRunViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = AUTH
    permission_classes = [IsAPPMStaffOrMSUser]
    serializer_class = ReportRunSerializer

    def get_queryset(self):
        from reporting.models import ReportRun
        user = self.request.user
        if getattr(user, "is_appm_staff", False):
            return ReportRun.objects.all().select_related("report")
        return ReportRun.objects.filter(
            requested_by=user
        ).select_related("report")


# ── APPM-only admin ViewSets ──────────────────────────────────────────────────

class WorkflowTaskViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = AUTH
    permission_classes = [IsAuthenticated, IsAPPMStaff]
    serializer_class = WorkflowTaskSerializer

    def get_queryset(self):
        from workflow.models import WorkflowTask
        return WorkflowTask.objects.all().select_related("assignee", "assignee_group")

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        from workflow.models import WorkflowTask
        try:
            task = WorkflowTask.objects.get(pk=pk)
        except WorkflowTask.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        notes = request.data.get("notes", "")
        task.complete(user=request.user, notes=notes)
        return Response(WorkflowTaskSerializer(WorkflowTask.objects.get(pk=pk)).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        from workflow.models import WorkflowTask
        try:
            task = WorkflowTask.objects.get(pk=pk)
        except WorkflowTask.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        notes = request.data.get("notes", "")
        task.cancel(notes=notes)
        return Response(WorkflowTaskSerializer(WorkflowTask.objects.get(pk=pk)).data)


class FundingSourceViewSet(viewsets.ReadOnlyModelViewSet):
    authentication_classes = AUTH
    permission_classes = [IsAuthenticated, IsAPPMStaff]
    serializer_class = FundingSourceSerializer

    def get_queryset(self):
        from funding.models import FundingSource
        return FundingSource.objects.all().prefetch_related("allocations")
