from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="AuditLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False)),
                ("event_type", models.CharField(max_length=20, choices=[
                    ("CREATE","Created"),("UPDATE","Updated"),("DELETE","Deleted"),
                    ("STATUS","Status Change"),("LOGIN","Login"),("LOGOUT","Logout"),
                    ("APPROVE","Approved"),("REJECT","Rejected"),("UPLOAD","Document Uploaded"),
                    ("DOWNLOAD","Document Downloaded"),("INVITE","Invite Sent"),("EXPORT","Export"),
                ])),
                ("entity_type", models.CharField(max_length=100)),
                ("entity_id",   models.CharField(max_length=50)),
                ("entity_ref",  models.CharField(blank=True, max_length=100)),
                ("ip_address",  models.GenericIPAddressField(blank=True, null=True)),
                ("user_agent",  models.TextField(blank=True)),
                ("old_value",   models.JSONField(blank=True, null=True)),
                ("new_value",   models.JSONField(blank=True, null=True)),
                ("notes",       models.TextField(blank=True)),
                ("timestamp",   models.DateTimeField(auto_now_add=True, db_index=True)),
                ("user", models.ForeignKey(
                    null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name="audit_entries", to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={"ordering": ["-timestamp"], "verbose_name": "Audit Log Entry", "verbose_name_plural": "Audit Log"},
        ),
        migrations.CreateModel(
            name="Notification",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False)),
                ("notification_type", models.CharField(max_length=100)),
                ("subject",   models.CharField(max_length=255)),
                ("message",   models.TextField()),
                ("entity_type", models.CharField(blank=True, max_length=100)),
                ("entity_id",   models.CharField(blank=True, max_length=50)),
                ("entity_ref",  models.CharField(blank=True, max_length=100)),
                ("channel",  models.CharField(max_length=10, default="BOTH", choices=[("IN_APP","In-App"),("EMAIL","Email"),("BOTH","Both")])),
                ("is_read",  models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("read_at",  models.DateTimeField(blank=True, null=True)),
                ("recipient", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="notifications", to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={"ordering": ["-created_at"], "verbose_name": "Notification"},
        ),
    ]
