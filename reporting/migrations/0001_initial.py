from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("members", "0003_userinvite"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="KPIDefinition",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False)),
                ("formula_key", models.CharField(max_length=60, unique=True,
                                                  verbose_name="Formula Key")),
                ("name", models.CharField(max_length=200, verbose_name="Name")),
                ("description", models.TextField(blank=True,
                                                  verbose_name="Description")),
                ("category", models.CharField(
                    choices=[("ORDER","Order & Fulfilment"),
                             ("QUALITY","Quality & Inspection"),
                             ("SHIPMENT","Shipment & Logistics"),
                             ("FUNDING","Funding & Planning")],
                    max_length=20, verbose_name="Category",
                )),
                ("unit", models.CharField(
                    choices=[("PERCENT","Percent (%)"),("DAYS","Days"),
                             ("COUNT","Count"),("RATIO","Ratio")],
                    default="PERCENT", max_length=10, verbose_name="Unit",
                )),
                ("target_value", models.DecimalField(
                    blank=True, decimal_places=2, max_digits=10, null=True,
                    verbose_name="Target Value",
                )),
                ("is_higher_better", models.BooleanField(
                    default=True, verbose_name="Higher is better")),
                ("is_active", models.BooleanField(default=True,
                                                   verbose_name="Active")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["category","name"],
                     "verbose_name": "KPI Definition",
                     "verbose_name_plural": "KPI Definitions"},
        ),
        migrations.CreateModel(
            name="KPISnapshot",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False)),
                ("value", models.DecimalField(decimal_places=4, max_digits=14,
                                               verbose_name="Value")),
                ("computed_at", models.DateTimeField(
                    default=django.utils.timezone.now,
                    verbose_name="Computed At")),
                ("period_label", models.CharField(blank=True, max_length=20,
                                                   verbose_name="Period Label")),
                ("notes", models.TextField(blank=True, verbose_name="Notes")),
                ("kpi", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="snapshots",
                    to="reporting.kpidefinition",
                    verbose_name="KPI",
                )),
                ("member_state", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="kpi_snapshots",
                    to="members.memberstate",
                    verbose_name="Member State",
                )),
            ],
            options={"ordering": ["-computed_at"],
                     "verbose_name": "KPI Snapshot",
                     "verbose_name_plural": "KPI Snapshots"},
        ),
        migrations.AddIndex(
            model_name="kpisnapshot",
            index=models.Index(
                fields=["kpi", "member_state", "-computed_at"],
                name="kpi_snapshot_lookup_idx",
            ),
        ),
        migrations.CreateModel(
            name="ReportDefinition",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False)),
                ("report_key", models.CharField(max_length=60, unique=True,
                                                verbose_name="Report Key")),
                ("name", models.CharField(max_length=200, verbose_name="Name")),
                ("description", models.TextField(blank=True,
                                                  verbose_name="Description")),
                ("report_type", models.CharField(
                    choices=[("KPI_SUMMARY","KPI Summary"),
                             ("ORDER_PIPELINE","Order Pipeline"),
                             ("COMPLAINT_LOG","Complaint Log"),
                             ("SHIPMENT_STATUS","Shipment Status"),
                             ("FUNDING_STATUS","Funding Status"),
                             ("PLAN_PROGRESS","Plan Progress"),
                             ("INSPECTION_LOG","Inspection Log")],
                    max_length=30, verbose_name="Report Type",
                )),
                ("parameters_schema", models.JSONField(
                    blank=True, default=dict,
                    verbose_name="Parameters Schema")),
                ("is_active", models.BooleanField(default=True,
                                                   verbose_name="Active")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="reports_created",
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={"ordering": ["report_type","name"],
                     "verbose_name": "Report Definition",
                     "verbose_name_plural": "Report Definitions"},
        ),
        migrations.CreateModel(
            name="ReportRun",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False)),
                ("parameters", models.JSONField(blank=True, default=dict,
                                                verbose_name="Parameters")),
                ("output_format", models.CharField(
                    choices=[("CSV","CSV"),("JSON","JSON"),("BOTH","CSV + JSON")],
                    default="CSV", max_length=10, verbose_name="Output Format",
                )),
                ("status", models.CharField(
                    choices=[("PENDING","Pending"),("RUNNING","Running"),
                             ("COMPLETED","Completed"),("FAILED","Failed")],
                    default="PENDING", max_length=20, verbose_name="Status",
                )),
                ("result_json", models.JSONField(blank=True, null=True,
                                                  verbose_name="Result (JSON)")),
                ("csv_path", models.CharField(blank=True, max_length=500,
                                               verbose_name="CSV File Path")),
                ("row_count", models.PositiveIntegerField(
                    blank=True, null=True, verbose_name="Row Count")),
                ("error_message", models.TextField(blank=True,
                                                    verbose_name="Error Message")),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("report", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="runs",
                    to="reporting.reportdefinition",
                    verbose_name="Report",
                )),
                ("triggered_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="report_runs",
                    to=settings.AUTH_USER_MODEL,
                    verbose_name="Triggered By",
                )),
            ],
            options={"ordering": ["-created_at"],
                     "verbose_name": "Report Run",
                     "verbose_name_plural": "Report Runs"},
        ),
    ]
