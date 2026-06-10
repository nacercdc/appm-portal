from decimal import Decimal
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django_fsm


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("catalogue", "0001_initial"),
        ("inquiries", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Quotation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True)),
                ("quotation_id", models.CharField(editable=False, max_length=20, unique=True)),
                ("version", models.PositiveSmallIntegerField(default=1)),
                ("issued_at", models.DateTimeField(blank=True, editable=False, null=True)),
                ("valid_until", models.DateField()),
                ("currency", models.CharField(
                    choices=[("USD", "US Dollar"), ("EUR", "Euro")],
                    default="USD", max_length=3,
                )),
                ("incoterms", models.CharField(
                    choices=[
                        ("CIF", "CIF — Cost, Insurance & Freight"),
                        ("FOB", "FOB — Free on Board"),
                        ("EXW", "EXW — Ex Works"),
                        ("DAP", "DAP — Delivered at Place"),
                    ],
                    default="CIF", max_length=3,
                )),
                ("total_amount", models.DecimalField(
                    decimal_places=2, default=Decimal("0.00"),
                    editable=False, max_digits=14,
                )),
                ("notes", models.TextField(blank=True)),
                ("status", django_fsm.FSMField(
                    choices=[
                        ("DRAFT", "Draft"),
                        ("ISSUED", "Issued to MS"),
                        ("ACCEPTED", "Accepted by MS"),
                        ("DECLINED", "Declined by MS"),
                        ("EXPIRED", "Expired"),
                        ("SUPERSEDED", "Superseded"),
                    ],
                    default="DRAFT", max_length=50, protected=True,
                )),
                ("responded_at", models.DateTimeField(blank=True, editable=False, null=True)),
                ("decline_reason", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("inquiry", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="quotations",
                    to="inquiries.inquiry",
                )),
                ("issued_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="quotations_issued",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("prepared_by", models.ForeignKey(
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="quotations_prepared",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("responded_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="quotations_responded",
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={"ordering": ["-created_at"],
                     "verbose_name": "Quotation",
                     "verbose_name_plural": "Quotations"},
        ),
        migrations.AddConstraint(
            model_name="quotation",
            constraint=models.UniqueConstraint(
                fields=["inquiry", "version"],
                name="unique_inquiry_version",
            ),
        ),
        migrations.CreateModel(
            name="QuotationLineItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True)),
                ("quantity", models.PositiveIntegerField()),
                ("unit_of_measure", models.CharField(blank=True, max_length=50)),
                ("unit_price", models.DecimalField(decimal_places=4, max_digits=12)),
                ("total_price", models.DecimalField(
                    decimal_places=2, default=Decimal("0.00"),
                    editable=False, max_digits=14,
                )),
                ("lead_time_days", models.PositiveSmallIntegerField(default=0)),
                ("notes", models.TextField(blank=True)),
                ("line_number", models.PositiveSmallIntegerField(default=0, editable=False)),
                ("inquiry_line", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="quotation_lines",
                    to="inquiries.inquirylineitem",
                )),
                ("product", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="quotation_lines",
                    to="catalogue.product",
                )),
                ("quotation", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="line_items",
                    to="quotations.quotation",
                )),
            ],
            options={"ordering": ["line_number", "pk"],
                     "verbose_name": "Quotation Line Item",
                     "verbose_name_plural": "Quotation Line Items"},
        ),
    ]
