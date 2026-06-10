# Generated for Sprint 9 — M16 Document Management

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django_fsm


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("members", "0003_userinvite"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Document",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("doc_id", models.CharField(editable=False, max_length=20, unique=True)),
                ("title", models.CharField(max_length=255)),
                ("description", models.TextField(blank=True)),
                ("doc_type", models.CharField(
                    choices=[
                        ("MOU", "Memorandum of Understanding"),
                        ("TNC", "Terms & Conditions"),
                        ("PURCHASE_ORDER", "Purchase Order"),
                        ("INVOICE", "Invoice"),
                        ("PACKING_LIST", "Packing List"),
                        ("INSPECTION_CERT", "Inspection Certificate"),
                        ("FUNDING_LETTER", "Funding Letter"),
                        ("PROOF_OF_DELIVERY", "Proof of Delivery"),
                        ("PLAN", "Procurement Plan"),
                        ("COMPLAINT_EVIDENCE", "Complaint Evidence"),
                        ("OTHER", "Other"),
                    ],
                    default="OTHER",
                    max_length=30,
                )),
                ("entity_type", models.CharField(blank=True, max_length=60)),
                ("entity_id", models.PositiveBigIntegerField(blank=True, null=True)),
                ("entity_ref", models.CharField(blank=True, max_length=40)),
                ("file_reference", models.CharField(blank=True, max_length=1000, help_text="Azure Blob path or local file path")),
                ("file_name", models.CharField(blank=True, max_length=255)),
                ("file_size_bytes", models.PositiveBigIntegerField(blank=True, null=True)),
                ("mime_type", models.CharField(blank=True, max_length=120)),
                ("status", django_fsm.FSMField(
                    choices=[
                        ("DRAFT", "Draft"),
                        ("SUBMITTED", "Submitted"),
                        ("VERIFIED", "Verified"),
                        ("REJECTED", "Rejected"),
                    ],
                    default="DRAFT",
                    max_length=50,
                    protected=True,
                )),
                ("rejection_reason", models.TextField(blank=True)),
                ("is_confidential", models.BooleanField(default=False, help_text="If True, only APPM staff can view this document in the portal")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("member_state", models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="documents",
                    to="members.memberstate",
                )),
                ("uploaded_by", models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="uploaded_documents",
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="DocumentVersion",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("version_number", models.PositiveIntegerField()),
                ("file_reference", models.CharField(max_length=1000)),
                ("file_name", models.CharField(blank=True, max_length=255)),
                ("file_size_bytes", models.PositiveBigIntegerField(blank=True, null=True)),
                ("mime_type", models.CharField(blank=True, max_length=120)),
                ("uploaded_at", models.DateTimeField(auto_now_add=True)),
                ("notes", models.TextField(blank=True)),
                ("document", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="versions",
                    to="documents.document",
                )),
                ("uploaded_by", models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="document_versions",
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={"ordering": ["-version_number"]},
        ),
        migrations.AddConstraint(
            model_name="documentversion",
            constraint=models.UniqueConstraint(
                fields=["document", "version_number"], name="unique_doc_version"
            ),
        ),
        migrations.AddIndex(
            model_name="document",
            index=models.Index(fields=["entity_type", "entity_id"], name="doc_entity_idx"),
        ),
        migrations.AddIndex(
            model_name="document",
            index=models.Index(fields=["member_state", "status"], name="doc_ms_status_idx"),
        ),
        migrations.AddIndex(
            model_name="document",
            index=models.Index(fields=["doc_type", "status"], name="doc_type_status_idx"),
        ),
    ]
