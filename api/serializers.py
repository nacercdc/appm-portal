"""
api/serializers.py
------------------
Sprint 10 — all DRF serializers for the APPM REST API.

Serializers are intentionally flat (no deep nesting) to keep
responses predictable and pagination-friendly.
"""
from rest_framework import serializers

from members.models import MemberState, User
from catalogue.models import ProductCategory, Product
from inquiries.models import Inquiry, InquiryLineItem
from quotations.models import Quotation, QuotationLineItem
from orders.models import Order, OrderLineItem
from shipments.models import Shipment
from receipts.models import ReceiptNote, InspectionReport
from complaints.models import Complaint, CaseNote
from notifications.models import Notification
from funding.models import FundingSource, FundingAllocation
from planning.models import PlanningCycle, ProcurementPlan, ProcurementPlanItem
from documents.models import Document, DocumentVersion
from workflow.models import WorkflowTask
from reporting.models import KPIDefinition, KPISnapshot, ReportDefinition, ReportRun


# ── Auth / User ───────────────────────────────────────────────────────────────

class MemberStateSerializer(serializers.ModelSerializer):
    class Meta:
        model = MemberState
        fields = ["id", "ms_id", "name", "country", "region", "status",
                  "base_currency", "agreement_status"]


class UserProfileSerializer(serializers.ModelSerializer):
    member_state = MemberStateSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "first_name", "last_name", "email",
                  "is_appm_staff", "member_state"]


# ── Catalogue ─────────────────────────────────────────────────────────────────

class ProductCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductCategory
        fields = ["id", "code", "name", "description"]


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Product
        fields = ["id", "product_code", "name", "description", "unit_of_measure",
                  "category", "category_name", "is_active", "notes"]


# ── Inquiries ─────────────────────────────────────────────────────────────────

class InquiryLineItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = InquiryLineItem
        fields = ["id", "line_number", "product", "product_name",
                  "quantity_requested", "unit_of_measure", "notes"]


class InquirySerializer(serializers.ModelSerializer):
    items = InquiryLineItemSerializer(many=True, read_only=True)
    member_state_name = serializers.CharField(
        source="member_state.name", read_only=True
    )

    class Meta:
        model = Inquiry
        fields = ["id", "inquiry_id", "title", "description", "status",
                  "member_state", "member_state_name", "submitted_by",
                  "expected_delivery_date", "created_at", "updated_at", "items"]
        read_only_fields = ["inquiry_id", "status", "submitted_by",
                            "created_at", "updated_at"]


class InquiryCreateSerializer(serializers.ModelSerializer):
    items = InquiryLineItemSerializer(many=True, required=False)

    class Meta:
        model = Inquiry
        fields = ["title", "description", "expected_delivery_date", "items"]

    def create(self, validated_data):
        items_data = validated_data.pop("items", [])
        inquiry = Inquiry.objects.create(**validated_data)
        for i, item in enumerate(items_data, start=1):
            InquiryLineItem.objects.create(
                inquiry=inquiry, line_number=i, **item
            )
        return inquiry


# ── Quotations ────────────────────────────────────────────────────────────────

class QuotationLineItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = QuotationLineItem
        fields = ["id", "line_number", "product", "product_name",
                  "quantity", "unit_price", "currency", "total_price"]


class QuotationSerializer(serializers.ModelSerializer):
    items = QuotationLineItemSerializer(many=True, read_only=True)
    inquiry_ref = serializers.CharField(
        source="inquiry.inquiry_id", read_only=True
    )

    class Meta:
        model = Quotation
        fields = ["id", "quotation_id", "inquiry", "inquiry_ref", "status",
                  "valid_until", "incoterms", "notes", "prepared_by",
                  "created_at", "updated_at", "items"]
        read_only_fields = ["quotation_id", "status", "prepared_by",
                            "created_at", "updated_at"]


# ── Orders ────────────────────────────────────────────────────────────────────

class OrderLineItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = OrderLineItem
        fields = ["id", "line_number", "product", "product_name",
                  "quantity_ordered", "unit_price", "currency"]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderLineItemSerializer(many=True, read_only=True)
    member_state_name = serializers.CharField(
        source="member_state.name", read_only=True
    )

    class Meta:
        model = Order
        fields = ["id", "order_id", "quotation", "member_state",
                  "member_state_name", "status", "delivery_address",
                  "expected_delivery_date", "created_by",
                  "created_at", "updated_at", "items"]
        read_only_fields = ["order_id", "status", "created_by",
                            "created_at", "updated_at"]


# ── Shipments ─────────────────────────────────────────────────────────────────

class ShipmentSerializer(serializers.ModelSerializer):
    order_ref = serializers.CharField(source="order.order_id", read_only=True)
    member_state_name = serializers.CharField(
        source="member_state.name", read_only=True
    )

    class Meta:
        model = Shipment
        fields = ["id", "shipment_id", "order", "order_ref", "member_state",
                  "member_state_name", "status", "carrier", "tracking_reference",
                  "origin_country", "destination_port", "incoterms",
                  "scheduled_dispatch_date", "actual_dispatch_date",
                  "estimated_arrival", "actual_arrival",
                  "delay_reason", "created_at", "updated_at"]
        read_only_fields = ["shipment_id", "status", "actual_dispatch_date",
                            "actual_arrival", "created_at", "updated_at"]


# ── Receipts ──────────────────────────────────────────────────────────────────

class ReceiptNoteSerializer(serializers.ModelSerializer):
    shipment_ref = serializers.CharField(
        source="shipment.shipment_id", read_only=True
    )
    member_state_name = serializers.CharField(
        source="member_state.name", read_only=True
    )

    class Meta:
        model = ReceiptNote
        fields = ["id", "receipt_id", "shipment", "shipment_ref",
                  "member_state", "member_state_name", "status",
                  "receipt_date", "notes", "received_by",
                  "created_at", "updated_at"]
        read_only_fields = ["receipt_id", "status", "received_by",
                            "created_at", "updated_at"]


class ReceiptNoteCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReceiptNote
        fields = ["shipment", "receipt_date", "notes"]


class InspectionReportSerializer(serializers.ModelSerializer):
    receipt_ref = serializers.CharField(
        source="receipt_note.receipt_id", read_only=True
    )

    class Meta:
        model = InspectionReport
        fields = ["id", "inspection_id", "receipt_note", "receipt_ref",
                  "member_state", "status", "inspection_date",
                  "summary", "inspector", "reviewed_by",
                  "created_at", "updated_at"]
        read_only_fields = ["inspection_id", "status", "reviewed_by",
                            "created_at", "updated_at"]


# ── Complaints ────────────────────────────────────────────────────────────────

class CaseNoteSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.username", read_only=True)

    class Meta:
        model = CaseNote
        fields = ["id", "note_text", "author", "author_name", "created_at"]
        read_only_fields = ["author", "created_at"]


class ComplaintSerializer(serializers.ModelSerializer):
    notes = CaseNoteSerializer(many=True, read_only=True)
    member_state_name = serializers.CharField(
        source="member_state.name", read_only=True
    )

    class Meta:
        model = Complaint
        fields = ["id", "complaint_id", "title", "description", "status",
                  "category", "severity", "member_state", "member_state_name",
                  "order", "shipment", "reported_by",
                  "created_at", "updated_at", "notes"]
        read_only_fields = ["complaint_id", "status", "reported_by",
                            "created_at", "updated_at"]


class ComplaintCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Complaint
        fields = ["title", "description", "category", "severity", "order", "shipment"]


# ── Notifications ─────────────────────────────────────────────────────────────

class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "event_type", "title", "body", "is_read",
                  "entity_type", "entity_id", "created_at"]
        read_only_fields = fields


# ── Funding ───────────────────────────────────────────────────────────────────

class FundingAllocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = FundingAllocation
        fields = ["id", "order", "amount_allocated", "currency",
                  "notes", "allocated_by", "allocated_at"]
        read_only_fields = ["allocated_by", "allocated_at"]


class FundingSourceSerializer(serializers.ModelSerializer):
    allocations = FundingAllocationSerializer(many=True, read_only=True)

    class Meta:
        model = FundingSource
        fields = ["id", "source_id", "name", "source_type", "donor",
                  "member_state", "total_amount", "currency",
                  "available_balance", "status",
                  "effective_from", "effective_to",
                  "created_at", "allocations"]
        read_only_fields = ["source_id", "available_balance", "created_at"]


# ── Planning ──────────────────────────────────────────────────────────────────

class PlanningCycleSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanningCycle
        fields = ["id", "cycle_id", "name", "cycle_type", "status",
                  "start_date", "end_date", "created_at"]
        read_only_fields = ["cycle_id", "created_at"]


class ProcurementPlanItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    is_converted = serializers.BooleanField(read_only=True)

    class Meta:
        model = ProcurementPlanItem
        fields = ["id", "line_number", "product", "product_name",
                  "quantity_planned", "unit_of_measure",
                  "estimated_unit_price", "currency",
                  "required_by_date", "notes", "is_converted"]


class ProcurementPlanSerializer(serializers.ModelSerializer):
    items = ProcurementPlanItemSerializer(many=True, read_only=True)
    member_state_name = serializers.CharField(
        source="member_state.name", read_only=True
    )
    cycle_name = serializers.CharField(source="cycle.name", read_only=True)
    estimated_total = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True
    )
    items_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ProcurementPlan
        fields = ["id", "plan_id", "title", "description", "status",
                  "member_state", "member_state_name", "cycle", "cycle_name",
                  "estimated_total", "items_count",
                  "rejection_reason", "created_at", "updated_at", "items"]
        read_only_fields = ["plan_id", "status", "rejection_reason",
                            "created_at", "updated_at"]


class ProcurementPlanCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProcurementPlan
        fields = ["title", "description", "cycle"]


# ── Documents ─────────────────────────────────────────────────────────────────

class DocumentVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentVersion
        fields = ["id", "version_number", "file_reference", "file_name",
                  "file_size_bytes", "mime_type", "uploaded_by", "uploaded_at", "notes"]
        read_only_fields = fields


class DocumentSerializer(serializers.ModelSerializer):
    versions = DocumentVersionSerializer(many=True, read_only=True)
    member_state_name = serializers.CharField(
        source="member_state.name", read_only=True
    )
    version_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Document
        fields = ["id", "doc_id", "title", "description", "doc_type", "status",
                  "member_state", "member_state_name",
                  "entity_type", "entity_id", "entity_ref",
                  "file_reference", "file_name", "file_size_bytes", "mime_type",
                  "is_confidential", "rejection_reason",
                  "version_count", "created_at", "updated_at", "versions"]
        read_only_fields = ["doc_id", "status", "rejection_reason",
                            "version_count", "created_at", "updated_at"]


# ── Workflow tasks ────────────────────────────────────────────────────────────

class WorkflowTaskSerializer(serializers.ModelSerializer):
    assignee_name = serializers.CharField(
        source="assignee.username", read_only=True
    )

    class Meta:
        model = WorkflowTask
        fields = ["id", "task_id", "task_type", "status", "title", "description",
                  "entity_type", "entity_id", "entity_ref",
                  "assignee", "assignee_name", "assignee_group",
                  "due_date", "completed_at", "notes",
                  "is_overdue", "created_at"]
        read_only_fields = ["task_id", "status", "completed_at",
                            "is_overdue", "created_at"]


# ── Reporting / KPIs ──────────────────────────────────────────────────────────

class KPIDefinitionSerializer(serializers.ModelSerializer):
    class Meta:
        model = KPIDefinition
        fields = ["id", "formula_key", "name", "description", "category",
                  "unit", "target_value", "is_higher_better", "is_active"]


class KPISnapshotSerializer(serializers.ModelSerializer):
    kpi_name = serializers.CharField(source="kpi.name", read_only=True)
    kpi_category = serializers.CharField(source="kpi.category", read_only=True)
    kpi_unit = serializers.CharField(source="kpi.unit", read_only=True)
    meets_target = serializers.BooleanField(read_only=True)
    member_state_name = serializers.SerializerMethodField()

    class Meta:
        model = KPISnapshot
        fields = ["id", "kpi", "kpi_name", "kpi_category", "kpi_unit",
                  "member_state", "member_state_name",
                  "value", "period_label", "meets_target", "computed_at"]

    def get_member_state_name(self, obj):
        return obj.member_state.name if obj.member_state else "Global"


class ReportDefinitionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReportDefinition
        fields = ["id", "report_key", "name", "description",
                  "report_type", "parameters_schema", "is_active"]


class ReportRunSerializer(serializers.ModelSerializer):
    report_key = serializers.CharField(source="report.report_key", read_only=True)

    class Meta:
        model = ReportRun
        fields = ["id", "report", "report_key", "status", "output_format",
                  "parameters", "result_json", "csv_path",
                  "row_count", "error_message",
                  "started_at", "completed_at", "requested_by"]
        read_only_fields = ["status", "result_json", "csv_path",
                            "row_count", "error_message",
                            "started_at", "completed_at"]
