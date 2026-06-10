from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django_fsm


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("catalogue", "0001_initial"),
        ("members", "0002_memberstate_agreement_status"),
        ("shipments", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ReceiptNote",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name="ID")),
                ("receipt_id", models.CharField(editable=False, max_length=20, unique=True,
                                                help_text="Auto-generated (e.g. RCT-2026-0001)")),
                ("shipment", models.OneToOneField(
                    help_text="Must be ARRIVED or DELIVERED (BR-WF009-02)",
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="receipt_note",
                    to="shipments.shipment",
                )),
                ("member_state", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="receipt_notes",
                    to="members.memberstate",
                )),
                ("receipt_date", models.DateField(
                    help_text="Date goods physically received by consignee"
                )),
                ("received_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="receipts_received",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("condition_notes", models.TextField(blank=True)),
                ("dispute_reason", models.TextField(blank=True)),
                ("status", django_fsm.FSMField(
                    choices=[
                        ("DRAFT", "Draft"),
                        ("SUBMITTED", "Submitted"),
                        ("ACKNOWLEDGED", "Acknowledged by APPM"),
                        ("DISPUTED", "Disputed"),
                    ],
                    default="DRAFT", max_length=50, protected=True,
                )),
                ("created_by", models.ForeignKey(
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="receipts_created",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "Receipt Note",
                "verbose_name_plural": "Receipt Notes",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="ReceiptLineItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name="ID")),
                ("receipt_note", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="line_items",
                    to="receipts.receiptnote",
                )),
                ("shipment_line", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="receipt_lines",
                    to="shipments.shipmentlineitem",
                )),
                ("product", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="receipt_lines",
                    to="catalogue.product",
                )),
                ("quantity_received", models.PositiveIntegerField()),
                ("unit_of_measure", models.CharField(blank=True, max_length=50)),
                ("condition", models.CharField(
                    choices=[
                        ("GOOD", "Good — acceptable condition"),
                        ("DAMAGED", "Damaged"),
                        ("SHORT", "Short — quantity less than shipped"),
                        ("EXPIRED", "Expired / near-expiry"),
                        ("OTHER", "Other — see notes"),
                    ],
                    default="GOOD", max_length=10,
                )),
                ("batch_number", models.CharField(blank=True, max_length=100)),
                ("notes", models.TextField(blank=True)),
                ("line_number", models.PositiveSmallIntegerField(default=0, editable=False)),
            ],
            options={
                "verbose_name": "Receipt Line Item",
                "verbose_name_plural": "Receipt Line Items",
                "ordering": ["line_number", "pk"],
            },
        ),
        migrations.CreateModel(
            name="InspectionReport",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name="ID")),
                ("inspection_id", models.CharField(editable=False, max_length=20, unique=True,
                                                    help_text="Auto-generated (e.g. INS-2026-0001)")),
                ("receipt_note", models.OneToOneField(
                    help_text="Must be ACKNOWLEDGED (BR-WF010-03)",
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="inspection_report",
                    to="receipts.receiptnote",
                )),
                ("member_state", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="inspection_reports",
                    to="members.memberstate",
                )),
                ("inspection_date", models.DateField(
                    help_text="Date inspection was performed"
                )),
                ("inspector", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="inspections_performed",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("overall_result", models.CharField(
                    choices=[
                        ("PASS", "Pass"), ("FAIL", "Fail"),
                        ("CONDITIONAL", "Conditional Pass"), ("PENDING", "Pending"),
                    ],
                    default="PENDING", max_length=12,
                )),
                ("non_conformance_notes", models.TextField(blank=True)),
                ("corrective_action", models.TextField(blank=True)),
                ("status", django_fsm.FSMField(
                    choices=[
                        ("DRAFT", "Draft"), ("SUBMITTED", "Submitted"),
                        ("PASSED", "Passed"), ("FAILED", "Failed"),
                        ("CONDITIONAL", "Conditional Pass"),
                    ],
                    default="DRAFT", max_length=50, protected=True,
                )),
                ("reviewed_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="inspections_reviewed",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("reviewed_at", models.DateTimeField(blank=True, editable=False, null=True)),
                ("created_by", models.ForeignKey(
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="inspections_created",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "Inspection Report",
                "verbose_name_plural": "Inspection Reports",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="InspectionLineItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name="ID")),
                ("inspection_report", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="line_items",
                    to="receipts.inspectionreport",
                )),
                ("receipt_line", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="inspection_lines",
                    to="receipts.receiptlineitem",
                )),
                ("product", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="inspection_lines",
                    to="catalogue.product",
                )),
                ("batch_number", models.CharField(blank=True, max_length=100)),
                ("quantity_inspected", models.PositiveIntegerField()),
                ("result", models.CharField(
                    choices=[
                        ("PASS", "Pass"), ("FAIL", "Fail"), ("CONDITIONAL", "Conditional"),
                    ],
                    default="PASS", max_length=12,
                )),
                ("non_conformance_notes", models.TextField(blank=True)),
                ("line_number", models.PositiveSmallIntegerField(default=0, editable=False)),
            ],
            options={
                "verbose_name": "Inspection Line Item",
                "verbose_name_plural": "Inspection Line Items",
                "ordering": ["line_number", "pk"],
            },
        ),
    ]
