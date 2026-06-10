from decimal import Decimal
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django_fsm


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("catalogue", "0001_initial"),
        ("members", "0002_memberstate_agreement_status"),
        ("quotations", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Order",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name="ID")),
                ("order_id", models.CharField(editable=False, max_length=20, unique=True,
                                              help_text="Auto-generated (e.g. ORD-2026-0001)")),
                ("quotation", models.OneToOneField(
                    help_text="Source quotation — must be ACCEPTED (BR-WF007-01)",
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="order",
                    to="quotations.quotation",
                )),
                ("member_state", models.ForeignKey(
                    help_text="Denormalised from quotation for filtering",
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="orders",
                    to="members.memberstate",
                )),
                ("confirmed_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="orders_confirmed",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("confirmed_at", models.DateTimeField(blank=True, editable=False, null=True)),
                ("expected_delivery_date", models.DateField(blank=True, null=True)),
                ("delivery_address", models.TextField(blank=True,
                                                       help_text="Consignee delivery address")),
                ("cancelled_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="orders_cancelled",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("cancelled_at", models.DateTimeField(blank=True, editable=False, null=True)),
                ("cancellation_reason", models.TextField(blank=True)),
                ("status", django_fsm.FSMField(
                    choices=[
                        ("PENDING", "Pending Confirmation"),
                        ("CONFIRMED", "Confirmed"),
                        ("IN_FULFILMENT", "In Fulfilment"),
                        ("COMPLETED", "Completed"),
                        ("CANCELLED", "Cancelled"),
                    ],
                    default="PENDING",
                    max_length=50,
                    protected=True,
                )),
                ("notes", models.TextField(blank=True)),
                ("created_by", models.ForeignKey(
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="orders_created",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "Order",
                "verbose_name_plural": "Orders",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="OrderLineItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name="ID")),
                ("order", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="line_items",
                    to="orders.order",
                )),
                ("quotation_line", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="order_lines",
                    to="quotations.quotationlineitem",
                )),
                ("product", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="order_lines",
                    to="catalogue.product",
                )),
                ("quantity_ordered", models.PositiveIntegerField()),
                ("quantity_delivered", models.PositiveIntegerField(
                    default=0,
                    help_text="Updated as shipments arrive (BR-WF007-05)",
                )),
                ("unit_of_measure", models.CharField(blank=True, max_length=50)),
                ("unit_price", models.DecimalField(
                    decimal_places=4, default=Decimal("0.0000"), max_digits=12,
                )),
                ("total_price", models.DecimalField(
                    decimal_places=2, default=Decimal("0.00"),
                    editable=False, max_digits=14,
                )),
                ("line_number", models.PositiveSmallIntegerField(default=0, editable=False)),
                ("notes", models.TextField(blank=True)),
            ],
            options={
                "verbose_name": "Order Line Item",
                "verbose_name_plural": "Order Line Items",
                "ordering": ["line_number", "pk"],
            },
        ),
    ]
