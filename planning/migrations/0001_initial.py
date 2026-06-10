from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django_fsm


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("members", "0003_userinvite"),
        ("catalogue", "0001_initial"),
        ("inquiries", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="PlanningCycle",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False)),
                ("cycle_id", models.CharField(editable=False, max_length=20,
                                              unique=True,
                                              verbose_name="Cycle ID")),
                ("name", models.CharField(max_length=100,
                                          verbose_name="Name")),
                ("cycle_type", models.CharField(
                    choices=[("ANNUAL","Annual"),("Q1","Q1 (Jan–Mar)"),
                             ("Q2","Q2 (Apr–Jun)"),("Q3","Q3 (Jul–Sep)"),
                             ("Q4","Q4 (Oct–Dec)")],
                    max_length=10, verbose_name="Cycle Type",
                )),
                ("year", models.PositiveSmallIntegerField(verbose_name="Year")),
                ("start_date", models.DateField(verbose_name="Start Date")),
                ("end_date", models.DateField(verbose_name="End Date")),
                ("submission_deadline", models.DateField(blank=True, null=True,
                                                         verbose_name="Submission Deadline")),
                ("status", models.CharField(
                    choices=[("OPEN","Open"),("CLOSED","Closed")],
                    default="OPEN", max_length=10, verbose_name="Status",
                )),
                ("notes", models.TextField(blank=True, verbose_name="Notes")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="cycles_created",
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={"ordering": ["-year","cycle_type"],
                     "verbose_name": "Planning Cycle",
                     "verbose_name_plural": "Planning Cycles"},
        ),
        migrations.CreateModel(
            name="ProcurementPlan",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False)),
                ("plan_id", models.CharField(editable=False, max_length=20,
                                             unique=True, verbose_name="Plan ID")),
                ("title", models.CharField(max_length=200, verbose_name="Title")),
                ("description", models.TextField(blank=True,
                                                  verbose_name="Description")),
                ("total_budget", models.DecimalField(blank=True,
                    decimal_places=2, max_digits=14, null=True,
                    verbose_name="Total Budget (USD)")),
                ("currency", models.CharField(default="USD", max_length=3,
                                              verbose_name="Currency")),
                ("status", django_fsm.FSMField(
                    default="DRAFT", max_length=50, protected=True,
                    verbose_name="Status",
                )),
                ("submitted_at", models.DateTimeField(blank=True, null=True)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("rejected_at", models.DateTimeField(blank=True, null=True)),
                ("rejection_reason", models.TextField(blank=True,
                                                       verbose_name="Rejection Reason")),
                ("notes", models.TextField(blank=True, verbose_name="Notes")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("cycle", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="plans",
                    to="planning.planningcycle",
                    verbose_name="Planning Cycle",
                )),
                ("member_state", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="procurement_plans",
                    to="members.memberstate",
                    verbose_name="Member State",
                )),
                ("created_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="plans_created",
                    to=settings.AUTH_USER_MODEL,
                    verbose_name="Created By",
                )),
                ("reviewed_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="plans_reviewed",
                    to=settings.AUTH_USER_MODEL,
                    verbose_name="Reviewed By",
                )),
            ],
            options={"ordering": ["-created_at"],
                     "verbose_name": "Procurement Plan",
                     "verbose_name_plural": "Procurement Plans"},
        ),
        migrations.AddConstraint(
            model_name="procurementplan",
            constraint=models.UniqueConstraint(
                fields=["member_state", "cycle"],
                name="unique_plan_per_ms_cycle",
            ),
        ),
        migrations.CreateModel(
            name="ProcurementPlanItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False)),
                ("line_number", models.PositiveSmallIntegerField(
                    editable=False, verbose_name="Line #")),
                ("estimated_quantity", models.PositiveIntegerField(
                    verbose_name="Estimated Quantity")),
                ("unit_of_measure", models.CharField(blank=True, max_length=50,
                                                      verbose_name="Unit of Measure")),
                ("estimated_budget", models.DecimalField(
                    blank=True, decimal_places=2, max_digits=14, null=True,
                    verbose_name="Estimated Budget (USD)")),
                ("priority", models.CharField(
                    choices=[("HIGH","High"),("MEDIUM","Medium"),("LOW","Low")],
                    default="MEDIUM", max_length=10, verbose_name="Priority",
                )),
                ("expected_delivery_date", models.DateField(
                    blank=True, null=True,
                    verbose_name="Expected Delivery Date")),
                ("notes", models.TextField(blank=True, verbose_name="Notes")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("plan", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="items", to="planning.procurementplan",
                    verbose_name="Plan",
                )),
                ("product", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="plan_items",
                    to="catalogue.product",
                    verbose_name="Product",
                )),
                ("inquiry_line_item", models.OneToOneField(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="plan_item",
                    to="inquiries.inquirylineitem",
                    verbose_name="Inquiry Line Item",
                )),
            ],
            options={"ordering": ["plan","line_number"],
                     "verbose_name": "Plan Item",
                     "verbose_name_plural": "Plan Items"},
        ),
        migrations.AddConstraint(
            model_name="procurementplanitem",
            constraint=models.UniqueConstraint(
                fields=["plan", "line_number"],
                name="unique_plan_line",
            ),
        ),
    ]
