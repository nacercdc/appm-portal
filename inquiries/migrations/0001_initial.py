from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django_fsm


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("catalogue", "0001_initial"),
        ("members", "0002_memberstate_agreement_status"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Inquiry",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True)),
                ("inquiry_id", models.CharField(editable=False, max_length=20, unique=True)),
                ("title", models.CharField(max_length=300)),
                ("description", models.TextField(blank=True)),
                ("expected_delivery_date", models.DateField(blank=True, null=True)),
                ("status", django_fsm.FSMField(
                    choices=[
                        ("DRAFT", "Draft"),
                        ("SUBMITTED", "Submitted"),
                        ("UNDER_REVIEW", "Under Review"),
                        ("ACCEPTED", "Accepted"),
                        ("REJECTED", "Rejected"),
                        ("CANCELLED", "Cancelled"),
                    ],
                    default="DRAFT",
                    max_length=50,
                    protected=True,
                )),
                ("submitted_at", models.DateTimeField(blank=True, editable=False, null=True)),
                ("reviewed_at", models.DateTimeField(blank=True, editable=False, null=True)),
                ("review_notes", models.TextField(blank=True)),
                ("rejection_reason", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("delivery_address", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="inquiries",
                    to="members.deliveryaddress",
                )),
                ("member_state", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="inquiries",
                    to="members.memberstate",
                )),
                ("reviewed_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="inquiries_reviewed",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("submitted_by", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="inquiries_submitted",
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={"ordering": ["-created_at"],
                     "verbose_name": "Inquiry",
                     "verbose_name_plural": "Inquiries"},
        ),
        migrations.CreateModel(
            name="InquiryLineItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True)),
                ("quantity_requested", models.PositiveIntegerField()),
                ("unit_of_measure", models.CharField(blank=True, max_length=50)),
                ("notes", models.TextField(blank=True)),
                ("line_number", models.PositiveSmallIntegerField(default=0, editable=False)),
                ("inquiry", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="line_items",
                    to="inquiries.inquiry",
                )),
                ("product", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="inquiry_lines",
                    to="catalogue.product",
                )),
            ],
            options={"ordering": ["line_number", "pk"],
                     "verbose_name": "Inquiry Line Item",
                     "verbose_name_plural": "Inquiry Line Items"},
        ),
        migrations.AddConstraint(
            model_name="inquirylineitem",
            constraint=models.UniqueConstraint(
                fields=["inquiry", "product"],
                name="unique_inquiry_product",
            ),
        ),
    ]
