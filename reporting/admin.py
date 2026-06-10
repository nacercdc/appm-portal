"""
reporting/admin.py
-------------------
M17 — Reporting & KPI Layer

APPM back-office (/admin/):
  KPIDefinitionAdmin   — catalog management
  KPISnapshotAdmin     — view snapshots; run-snapshot action
  ReportDefinitionAdmin — report catalog
  ReportRunAdmin       — run history; run-now action (CSV + JSON)

MS portal (/portal/):
  KPISnapshotMSAdmin   — own member-state snapshots, read-only
"""
import csv
import io
import json
import os
import tempfile
from decimal import Decimal

from django.contrib import admin, messages
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from appm.admin_sites import appm_admin, ms_portal
from .models import KPIDefinition, KPISnapshot, ReportDefinition, ReportRun


# ── KPI Definition ────────────────────────────────────────────────

@admin.register(KPIDefinition, site=appm_admin)
class KPIDefinitionAdmin(admin.ModelAdmin):
    list_display  = ("formula_key", "name", "category", "unit",
                     "target_value", "is_higher_better", "is_active")
    list_filter   = ("category", "unit", "is_active")
    search_fields = ("formula_key", "name")
    readonly_fields = ("created_at", "updated_at")


# ── KPI Snapshot ─────────────────────────────────────────────────

@admin.register(KPISnapshot, site=appm_admin)
class KPISnapshotAdmin(admin.ModelAdmin):
    list_display  = ("kpi", "member_state", "value_display", "period_label",
                     "meets_target_display", "computed_at")
    list_filter   = ("kpi__category", "member_state", "period_label")
    search_fields = ("kpi__formula_key", "kpi__name")
    readonly_fields = ("kpi", "member_state", "value", "period_label",
                       "computed_at", "meets_target_display")
    actions       = ["run_global_snapshot_action"]

    @admin.display(description="Value")
    def value_display(self, obj):
        unit_map = {"PERCENT": "%", "DAYS": " days", "COUNT": "", "RATIO": ""}
        return f"{obj.value}{unit_map.get(obj.kpi.unit, '')}"

    @admin.display(description="On target?", boolean=True)
    def meets_target_display(self, obj):
        return obj.meets_target

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.action(description="📊 Compute global KPI snapshots now")
    def run_global_snapshot_action(self, request, queryset):
        from reporting.kpis import snapshot_all
        period = timezone.now().strftime("%Y-%m")
        try:
            pks = snapshot_all(member_state=None, period_label=period)
            self.message_user(
                request,
                f"{len(pks)} global KPI snapshot(s) created for {period}.",
                messages.SUCCESS,
            )
        except Exception as exc:
            self.message_user(request, f"Snapshot failed: {exc}", messages.ERROR)


# ── Report Definition ─────────────────────────────────────────────

@admin.register(ReportDefinition, site=appm_admin)
class ReportDefinitionAdmin(admin.ModelAdmin):
    list_display  = ("report_key", "name", "report_type", "is_active", "created_at")
    list_filter   = ("report_type", "is_active")
    search_fields = ("report_key", "name")
    readonly_fields = ("created_at", "updated_at")

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


# ── Report Run ────────────────────────────────────────────────────

@admin.register(ReportRun, site=appm_admin)
class ReportRunAdmin(admin.ModelAdmin):
    list_display  = ("report", "status", "output_format", "row_count",
                     "triggered_by", "created_at", "completed_at")
    list_filter   = ("status", "output_format", "report__report_type")
    search_fields = ("report__name", "triggered_by__username")
    readonly_fields = ("status", "result_json", "csv_path", "row_count",
                       "error_message", "started_at", "completed_at",
                       "created_at")
    actions       = ["run_report_action"]

    def has_change_permission(self, request, obj=None):
        return obj is None  # allow list view edits (filters only)

    @admin.action(description="▶️ Run selected reports (CSV + JSON)")
    def run_report_action(self, request, queryset):
        """
        Execute each selected ReportDefinition as a new ReportRun.
        Builds a ReportRun for each selected report definition row
        (queryset here is ReportRun, so we use their report FK).
        """
        from reporting.runners import execute_report
        created = 0
        for run in queryset.filter(status=ReportRun.Status.PENDING):
            try:
                execute_report(run, user=request.user)
                created += 1
            except Exception as exc:
                run.mark_failed(str(exc))
        self.message_user(
            request,
            f"{created} report(s) executed.",
            messages.SUCCESS,
        )

    def save_model(self, request, obj, form, change):
        if not change:
            obj.triggered_by = request.user
        super().save_model(request, obj, form, change)


# ── MS Portal: KPI Snapshots (own MS, read-only) ──────────────────

@admin.register(KPISnapshot, site=ms_portal)
class KPISnapshotMSAdmin(admin.ModelAdmin):
    list_display  = ("kpi", "value_display", "period_label",
                     "meets_target_display", "computed_at")
    list_filter   = ("kpi__category", "period_label")
    search_fields = ("kpi__formula_key", "kpi__name")
    readonly_fields = ("kpi", "member_state", "value", "period_label",
                       "computed_at")

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        if request.user.member_state:
            return qs.filter(member_state=request.user.member_state)
        return qs.none()

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Value")
    def value_display(self, obj):
        unit_map = {"PERCENT": "%", "DAYS": " days", "COUNT": "", "RATIO": ""}
        return f"{obj.value}{unit_map.get(obj.kpi.unit, '')}"

    @admin.display(description="On target?", boolean=True)
    def meets_target_display(self, obj):
        return obj.meets_target
