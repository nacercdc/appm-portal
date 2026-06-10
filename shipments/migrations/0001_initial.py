from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django_fsm


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("catalogue", "0001_initial"),
        ("members", "0002_memberstate_agreement_status"),
        ("orders", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Shipment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name="ID")),
                ("shipment_id", models.CharField(editable=False, max_length=20, unique=True,
                                                  help_text="Auto-generated (e.g. SHP-2026-0001)")),
                ("order", models.ForeignKey(
                    help_text="Must be CONFIRMED or IN_FULFILMENT (BR-WF008-01)",
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="shipments",
                    to="orders.order",
                )),
                ("member_state", models.ForeignKey(
                    help_text="Denormalised from order for filtering",
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="shipments",
                    to="members.memberstate",
                )),
                ("carrier", models.CharField(blank=True, max_length=200,
                                              help_text="Shipping carrier / freight forwarder")),
                ("tracking_reference", models.CharField(blank=True, max_length=100,
                                                         help_text="Carrier tracking / AWB / BL number")),
                ("origin_country", models.CharField(blank=True, max_length=100)),
                ("destination_port", models.CharField(blank=True, max_length=200,
                                                       help_text="Port / border crossing / airport of entry")),
                ("incoterms", models.CharField(blank=True, max_length=3,
                                               help_text="Incoterms — inherited from quotation")),
                ("scheduled_dispatch_date", models.DateField(blank=True, null=True)),
                ("actual_dispatch_date", models.DateField(blank=True, editable=False, null=True)),
                ("estimated_arrival", models.DateField(blank=True, null=True)),
                ("actual_arrival", models.DateField(
                    blank=True, null=True,
                    help_text="Required before ARRIVED transition (BR-WF008-04)",
                )),
                ("delay_reason", models.TextField(blank=True)),
                ("cancellation_reason", models.TextField(blank=True)),
                ("status", django_fsm.FSMField(
                    choices=[
                        ("SCHEDULED", "Scheduled"),
                        ("DISPATCHED", "Dispatched"),
                        ("IN_TRANSIT", "In Transit"),
                        ("DELAYED", "Delayed"),
                        ("ARRIVED", "Arrived at Destination"),
                        ("DELIVERED", "Delivered to Consignee"),
                        ("CANCELLED", "Cancelled"),
                    ],
                    default="SCHEDULED",
                    max_length=50,
                    protected=True,
                )),
                ("notes", models.TextField(blank=True)),
                ("created_by", models.ForeignKey(
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="shipments_created",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "Shipment",
                "verbose_name_plural": "Shipments",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="ShipmentLineItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name="ID")),
                ("shipment", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="line_items",
                    to="shipments.shipment",
                )),
                ("order_line", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="shipment_lines",
                    to="orders.orderlineitem",
                )),
                ("product", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="shipment_lines",
                    to="catalogue.product",
                )),
                ("quantity_shipped", models.PositiveIntegerField()),
                ("unit_of_measure", models.CharField(blank=True, max_length=50)),
                ("batch_number", models.CharField(blank=True, max_length=100,
                                                   help_text="Manufacturer batch / lot number")),
                ("expiry_date", models.DateField(blank=True, null=True,
                                                  help_text="Product expiry date from batch")),
                ("line_number", models.PositiveSmallIntegerField(default=0, editable=False)),
                ("notes", models.TextField(blank=True)),
            ],
            options={
                "verbose_name": "Shipment Line Item",
                "verbose_name_plural": "Shipment Line Items",
                "ordering": ["line_number", "pk"],
            },
        ),
    ]
