"""
reporting/runners.py
---------------------
Report execution engine.

execute_report(run, user=None) — runs a ReportRun synchronously,
  populates result_json, writes CSV to a temp file, updates run status.

Each report_type has a dedicated builder function that returns
(rows: list[dict], headers: list[str]).
"""
import csv
import io
import json
import os
import tempfile
from datetime import date

from django.utils import timezone

from .models import ReportRun


# ── Builder dispatch ──────────────────────────────────────────────

def _build_kpi_summary(params):
    from reporting.kpis import compute_all
    from members.models import MemberState
    ms_id = params.get("member_state_id")
    member_state = None
    if ms_id:
        try:
            member_state = MemberState.objects.get(pk=ms_id)
        except MemberState.DoesNotExist:
            pass
    results = compute_all(member_state=member_state)
    headers = ["formula_key", "value"]
    rows = [{"formula_key": k, "value": str(v) if v is not None else "N/A"}
            for k, v in results.items()]
    return rows, headers


def _build_order_pipeline(params):
    from orders.models import Order
    qs = Order.objects.select_related("member_state", "quotation")
    if params.get("member_state_id"):
        qs = qs.filter(member_state_id=params["member_state_id"])
    if params.get("status"):
        qs = qs.filter(status=params["status"])
    headers = ["order_id", "member_state", "status", "expected_delivery_date",
               "created_at"]
    rows = [{"order_id": o.order_id,
             "member_state": str(o.member_state),
             "status": o.status,
             "expected_delivery_date": str(o.expected_delivery_date or ""),
             "created_at": o.created_at.strftime("%Y-%m-%d")}
            for o in qs]
    return rows, headers


def _build_complaint_log(params):
    from complaints.models import Complaint
    qs = Complaint.objects.select_related("member_state", "order")
    if params.get("member_state_id"):
        qs = qs.filter(member_state_id=params["member_state_id"])
    if params.get("status"):
        qs = qs.filter(status=params["status"])
    headers = ["complaint_id", "member_state", "order_id", "type",
               "priority", "status", "created_at"]
    rows = [{"complaint_id": c.complaint_id,
             "member_state": str(c.member_state),
             "order_id": c.order.order_id if c.order else "",
             "type": c.complaint_type,
             "priority": c.priority,
             "status": c.status,
             "created_at": c.created_at.strftime("%Y-%m-%d")}
            for c in qs]
    return rows, headers


def _build_shipment_status(params):
    from shipments.models import Shipment
    qs = Shipment.objects.select_related("order__member_state")
    if params.get("member_state_id"):
        qs = qs.filter(order__member_state_id=params["member_state_id"])
    if params.get("status"):
        qs = qs.filter(status=params["status"])
    headers = ["shipment_id", "order_id", "member_state", "status",
               "dispatched_at", "expected_delivery_date", "arrived_at"]
    rows = [{"shipment_id": s.shipment_id,
             "order_id": s.order.order_id,
             "member_state": str(s.order.member_state),
             "status": s.status,
             "dispatched_at": str(s.dispatched_at or ""),
             "expected_delivery_date": str(s.expected_delivery_date or ""),
             "arrived_at": str(s.arrived_at or "")}
            for s in qs]
    return rows, headers


def _build_funding_status(params):
    from funding.models import FundingSource
    from django.db.models import Sum
    qs = FundingSource.objects.all()
    if params.get("status"):
        qs = qs.filter(status=params["status"])
    headers = ["fund_id", "name", "donor", "total_amount", "committed_amount",
               "available_balance", "currency", "status"]
    rows = [{"fund_id": f.fund_id,
             "name": f.name,
             "donor": f.donor,
             "total_amount": str(f.total_amount),
             "committed_amount": str(f.committed_amount),
             "available_balance": str(f.available_balance),
             "currency": f.currency,
             "status": f.status}
            for f in qs]
    return rows, headers


def _build_plan_progress(params):
    from planning.models import ProcurementPlan
    qs = ProcurementPlan.objects.select_related("member_state", "cycle")
    if params.get("member_state_id"):
        qs = qs.filter(member_state_id=params["member_state_id"])
    headers = ["plan_id", "member_state", "cycle", "status",
               "items_count", "converted_items_count", "estimated_total"]
    rows = [{"plan_id": p.plan_id,
             "member_state": str(p.member_state),
             "cycle": str(p.cycle),
             "status": p.status,
             "items_count": p.items_count,
             "converted_items_count": p.converted_items_count,
             "estimated_total": str(p.estimated_total)}
            for p in qs]
    return rows, headers


def _build_inspection_log(params):
    from receipts.models import InspectionReport
    qs = InspectionReport.objects.select_related(
        "receipt_note__order__member_state")
    if params.get("member_state_id"):
        qs = qs.filter(
            receipt_note__order__member_state_id=params["member_state_id"])
    if params.get("status"):
        qs = qs.filter(status=params["status"])
    headers = ["report_id", "member_state", "order_id", "status",
               "inspection_date", "reviewed_by"]
    rows = [{"report_id": r.report_id,
             "member_state": str(r.receipt_note.order.member_state),
             "order_id": r.receipt_note.order.order_id,
             "status": r.status,
             "inspection_date": str(r.inspection_date or ""),
             "reviewed_by": str(r.reviewed_by) if r.reviewed_by else ""}
            for r in qs]
    return rows, headers


BUILDERS = {
    "KPI_SUMMARY":     _build_kpi_summary,
    "ORDER_PIPELINE":  _build_order_pipeline,
    "COMPLAINT_LOG":   _build_complaint_log,
    "SHIPMENT_STATUS": _build_shipment_status,
    "FUNDING_STATUS":  _build_funding_status,
    "PLAN_PROGRESS":   _build_plan_progress,
    "INSPECTION_LOG":  _build_inspection_log,
}


# ── Execute ───────────────────────────────────────────────────────

def execute_report(run: ReportRun, user=None):
    """
    Run a ReportRun synchronously.
    Populates result_json and writes CSV to a temp file.
    Updates run.status to COMPLETED or FAILED.
    """
    run.mark_running()
    try:
        builder = BUILDERS.get(run.report.report_type)
        if not builder:
            raise ValueError(
                f"No builder for report_type '{run.report.report_type}'")

        rows, headers = builder(run.parameters or {})

        result_json = {"headers": headers, "rows": rows}
        csv_path = ""

        # Write CSV
        if run.output_format in (ReportRun.OutputFormat.CSV,
                                  ReportRun.OutputFormat.BOTH):
            tmp = tempfile.NamedTemporaryFile(
                mode="w", suffix=".csv",
                prefix=f"report_{run.report.report_key}_",
                delete=False, newline="",
            )
            writer = csv.DictWriter(tmp, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)
            tmp.close()
            csv_path = tmp.name

        # Store JSON result
        if run.output_format == ReportRun.OutputFormat.CSV:
            result_json = None  # don't store if CSV-only

        run.mark_completed(
            result_json=result_json,
            csv_path=csv_path,
            row_count=len(rows),
        )
    except Exception as exc:
        run.mark_failed(str(exc))
        raise
