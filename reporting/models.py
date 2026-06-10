"""
reporting/models.py
--------------------
M17 — Reporting & KPI Layer

Models:
  KPIDefinition  — catalog of KPIs (formula_key, unit, target, category)
  KPISnapshot    — point-in-time computed value, optionally scoped to a member state
  ReportDefinition — named report template with parameter schema
  ReportRun      — execution log: who ran it, when, result (JSON + CSV path)
"""
import json

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class KPIDefinition(models.Model):

    class Category(models.TextChoices):
        ORDER      = "ORDER",      _("Order & Fulfilment")
        QUALITY    = "QUALITY",    _("Quality & Inspection")
        SHIPMENT   = "SHIPMENT",   _("Shipment & Logistics")
        FUNDING    = "FUNDING",    _("Funding & Planning")

    class Unit(models.TextChoices):
        PERCENT = "PERCENT", _("Percent (%)")
        DAYS    = "DAYS",    _("Days")
        COUNT   = "COUNT",   _("Count")
        RATIO   = "RATIO",   _("Ratio")

    formula_key  = models.CharField(max_length=60, unique=True,
                                    verbose_name=_("Formula Key"),
                                    help_text=_("Matches a key in the KPI engine registry"))
    name         = models.CharField(max_length=200, verbose_name=_("Name"))
    description  = models.TextField(blank=True, verbose_name=_("Description"))
    category     = models.CharField(max_length=20, choices=Category.choices,
                                    verbose_name=_("Category"))
    unit         = models.CharField(max_length=10, choices=Unit.choices,
                                    default=Unit.PERCENT, verbose_name=_("Unit"))
    target_value = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        verbose_name=_("Target Value"),
        help_text=_("Desired value (e.g. 95.00 for 95%)"),
    )
    is_higher_better = models.BooleanField(
        default=True,
        verbose_name=_("Higher is better"),
        help_text=_("If False, lower values are desirable (e.g. cycle time)"),
    )
    is_active    = models.BooleanField(default=True, verbose_name=_("Active"))
    created_at   = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category", "name"]
        verbose_name = _("KPI Definition")
        verbose_name_plural = _("KPI Definitions")

    def __str__(self):
        return f"[{self.category}] {self.name}"


class KPISnapshot(models.Model):
    """Point-in-time computed KPI value. Stored by the Celery beat task."""

    kpi          = models.ForeignKey(
        KPIDefinition, on_delete=models.CASCADE,
        related_name="snapshots", verbose_name=_("KPI"),
    )
    member_state = models.ForeignKey(
        "members.MemberState", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="kpi_snapshots",
        verbose_name=_("Member State"),
        help_text=_("Null = global (all member states)"),
    )
    value        = models.DecimalField(
        max_digits=14, decimal_places=4, verbose_name=_("Value"),
    )
    computed_at  = models.DateTimeField(default=timezone.now,
                                        verbose_name=_("Computed At"))
    period_label = models.CharField(
        max_length=20, blank=True, verbose_name=_("Period Label"),
        help_text=_("e.g. '2026-06', '2026-Q2', '2026'"),
    )
    notes        = models.TextField(blank=True, verbose_name=_("Notes"))

    class Meta:
        ordering = ["-computed_at"]
        verbose_name = _("KPI Snapshot")
        verbose_name_plural = _("KPI Snapshots")
        indexes = [
            models.Index(fields=["kpi", "member_state", "-computed_at"]),
        ]

    def __str__(self):
        scope = self.member_state.name if self.member_state else "Global"
        return (f"{self.kpi.formula_key} | {scope} | "
                f"{self.value} {self.kpi.unit} @ {self.computed_at:%Y-%m-%d}")

    @property
    def meets_target(self):
        if self.kpi.target_value is None:
            return None
        if self.kpi.is_higher_better:
            return self.value >= self.kpi.target_value
        return self.value <= self.kpi.target_value


class ReportDefinition(models.Model):

    class ReportType(models.TextChoices):
        KPI_SUMMARY     = "KPI_SUMMARY",     _("KPI Summary")
        ORDER_PIPELINE  = "ORDER_PIPELINE",  _("Order Pipeline")
        COMPLAINT_LOG   = "COMPLAINT_LOG",   _("Complaint Log")
        SHIPMENT_STATUS = "SHIPMENT_STATUS", _("Shipment Status")
        FUNDING_STATUS  = "FUNDING_STATUS",  _("Funding Status")
        PLAN_PROGRESS   = "PLAN_PROGRESS",   _("Plan Progress")
        INSPECTION_LOG  = "INSPECTION_LOG",  _("Inspection Log")

    report_key   = models.CharField(max_length=60, unique=True,
                                    verbose_name=_("Report Key"))
    name         = models.CharField(max_length=200, verbose_name=_("Name"))
    description  = models.TextField(blank=True, verbose_name=_("Description"))
    report_type  = models.CharField(max_length=30, choices=ReportType.choices,
                                    verbose_name=_("Report Type"))
    # JSON schema describing accepted filter parameters
    parameters_schema = models.JSONField(
        default=dict, blank=True,
        verbose_name=_("Parameters Schema"),
        help_text=_("JSON object describing accepted filter params"),
    )
    is_active    = models.BooleanField(default=True, verbose_name=_("Active"))
    created_by   = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="reports_created",
    )
    created_at   = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["report_type", "name"]
        verbose_name = _("Report Definition")
        verbose_name_plural = _("Report Definitions")

    def __str__(self):
        return f"[{self.report_type}] {self.name}"


class ReportRun(models.Model):

    class Status(models.TextChoices):
        PENDING   = "PENDING",   _("Pending")
        RUNNING   = "RUNNING",   _("Running")
        COMPLETED = "COMPLETED", _("Completed")
        FAILED    = "FAILED",    _("Failed")

    class OutputFormat(models.TextChoices):
        CSV  = "CSV",  _("CSV")
        JSON = "JSON", _("JSON")
        BOTH = "BOTH", _("CSV + JSON")

    report       = models.ForeignKey(
        ReportDefinition, on_delete=models.PROTECT,
        related_name="runs", verbose_name=_("Report"),
    )
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="report_runs",
        verbose_name=_("Triggered By"),
    )
    parameters   = models.JSONField(
        default=dict, blank=True,
        verbose_name=_("Parameters"),
        help_text=_("Filter parameters used for this run"),
    )
    output_format = models.CharField(
        max_length=10, choices=OutputFormat.choices,
        default=OutputFormat.CSV, verbose_name=_("Output Format"),
    )
    status       = models.CharField(max_length=20, choices=Status.choices,
                                    default=Status.PENDING,
                                    verbose_name=_("Status"))
    result_json  = models.JSONField(
        null=True, blank=True, verbose_name=_("Result (JSON)"),
    )
    csv_path     = models.CharField(
        max_length=500, blank=True, verbose_name=_("CSV File Path"),
    )
    row_count    = models.PositiveIntegerField(
        null=True, blank=True, verbose_name=_("Row Count"),
    )
    error_message = models.TextField(blank=True, verbose_name=_("Error Message"))
    started_at   = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Report Run")
        verbose_name_plural = _("Report Runs")

    def __str__(self):
        return (f"{self.report.name} | {self.status} "
                f"| {self.created_at:%Y-%m-%d %H:%M}")

    def mark_running(self):
        self.status = self.Status.RUNNING
        self.started_at = timezone.now()
        self.save(update_fields=["status", "started_at"])

    def mark_completed(self, result_json=None, csv_path="", row_count=None):
        self.status = self.Status.COMPLETED
        self.completed_at = timezone.now()
        if result_json is not None:
            self.result_json = result_json
        if csv_path:
            self.csv_path = csv_path
        if row_count is not None:
            self.row_count = row_count
        self.save(update_fields=["status", "completed_at", "result_json",
                                  "csv_path", "row_count"])

    def mark_failed(self, error: str):
        self.status = self.Status.FAILED
        self.error_message = error
        self.completed_at = timezone.now()
        self.save(update_fields=["status", "error_message", "completed_at"])
