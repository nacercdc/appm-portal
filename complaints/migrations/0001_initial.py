from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django_fsm


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("members", "0002_memberstate_agreement_status"),
        ("orders", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Complaint",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name="ID")),
                ("complaint_id", models.CharField(editable=False, max_length=20, unique=True,
                                                   help_text="Auto-generated (e.g. CMP-2026-0001)")),
                ("order", models.ForeignKey(
                    help_text="Order this complaint relates to (BR-WF011-02)",
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="complaints",
                    to="orders.order",
                )),
                ("member_state", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="complaints",
                    to="members.memberstate",
                )),
                ("complaint_type", models.CharField(
                    choices=[
                        ("QUALITY", "Product Quality"),
                        ("QUANTITY", "Quantity Discrepancy"),
                        ("DELIVERY", "Delivery / Logistics"),
                        ("DOCUMENTATION", "Documentation"),
                        ("PRICING", "Pricing / Invoicing"),
                        ("OTHER", "Other"),
                    ],
                    default="OTHER", max_length=15,
                )),
                ("priority", models.CharField(
                    choices=[
                        ("LOW", "Low"), ("MEDIUM", "Medium"),
                        ("HIGH", "High"), ("CRITICAL", "Critical"),
                    ],
                    default="MEDIUM", max_length=8,
                )),
                ("title", models.CharField(max_length=300)),
                ("description", models.TextField()),
                ("submitted_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="complaints_submitted",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("submitted_at", models.DateTimeField(blank=True, editable=False, null=True)),
                ("assigned_to", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="complaints_assigned",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("resolution_notes", models.TextField(blank=True)),
                ("resolved_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="complaints_resolved",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("resolved_at", models.DateTimeField(blank=True, editable=False, null=True)),
                ("status", django_fsm.FSMField(
                    choices=[
                        ("OPEN", "Open"),
                        ("UNDER_INVESTIGATION", "Under Investigation"),
                        ("ESCALATED", "Escalated"),
                        ("RESOLVED", "Resolved"),
                        ("CLOSED", "Closed"),
                    ],
                    default="OPEN", max_length=50, protected=True,
                )),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "Complaint",
                "verbose_name_plural": "Complaints",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="CaseNote",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name="ID")),
                ("complaint", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="case_notes",
                    to="complaints.complaint",
                )),
                ("author", models.ForeignKey(
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="case_notes_authored",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("note", models.TextField()),
                ("is_internal", models.BooleanField(
                    default=False,
                    help_text="Internal notes visible to APPM only",
                )),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "verbose_name": "Case Note",
                "verbose_name_plural": "Case Notes",
                "ordering": ["created_at"],
            },
        ),
    ]
