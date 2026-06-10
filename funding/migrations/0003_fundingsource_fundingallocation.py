from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):

    dependencies = [
        ("funding", "0002_rename_funding_fx_currency_idx_funding_fxr_from_cu_62ba37_idx_and_more"),
        ("orders", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="FundingSource",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False)),
                ("fund_id", models.CharField(editable=False, max_length=20, unique=True)),
                ("name", models.CharField(max_length=255)),
                ("donor", models.CharField(blank=True, max_length=255)),
                ("fund_type", models.CharField(
                    choices=[("GRANT","Grant"), ("LOAN","Loan"),
                             ("BUDGET_LINE","Budget Line"), ("REVOLVING","Revolving Fund"),
                             ("OTHER","Other")],
                    default="GRANT", max_length=20,
                )),
                ("currency", models.CharField(default="USD", max_length=3)),
                ("total_amount", models.DecimalField(decimal_places=2, max_digits=18)),
                ("start_date", models.DateField(blank=True, null=True)),
                ("end_date", models.DateField(blank=True, null=True)),
                ("status", models.CharField(
                    choices=[("ACTIVE","Active"), ("SUSPENDED","Suspended"),
                             ("EXHAUSTED","Exhausted"), ("CLOSED","Closed")],
                    default="ACTIVE", max_length=20,
                )),
                ("notes", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(
                    null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name="funding_sources_created",
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={"ordering": ["-created_at"],
                     "verbose_name": "Funding Source",
                     "verbose_name_plural": "Funding Sources"},
        ),
        migrations.CreateModel(
            name="FundingAllocation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False)),
                ("committed_amount", models.DecimalField(decimal_places=2, max_digits=18)),
                ("currency", models.CharField(default="USD", max_length=3)),
                ("allocation_date", models.DateField(default=django.utils.timezone.now)),
                ("notes", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("allocated_by", models.ForeignKey(
                    null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name="funding_allocations_created",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("funding_source", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="allocations",
                    to="funding.fundingsource",
                )),
                ("order", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="funding_allocations",
                    to="orders.order",
                )),
            ],
            options={"ordering": ["-created_at"],
                     "verbose_name": "Funding Allocation",
                     "verbose_name_plural": "Funding Allocations"},
        ),
        migrations.AlterUniqueTogether(
            name="fundingallocation",
            unique_together={("funding_source", "order")},
        ),
    ]
