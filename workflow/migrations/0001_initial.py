from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="WorkflowTask",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False)),
                ("entity_type", models.CharField(max_length=60,
                                                  verbose_name="Entity Type")),
                ("entity_id", models.CharField(max_length=30,
                                               verbose_name="Entity ID")),
                ("entity_ref", models.CharField(blank=True, max_length=200,
                                                verbose_name="Entity Reference")),
                ("task_type", models.CharField(
                    choices=[("APPROVE","Approve"),("REVIEW","Review"),
                             ("CONFIRM","Confirm"),("SIGN_OFF","Sign Off"),
                             ("ACKNOWLEDGE","Acknowledge"),
                             ("SUBMIT","Submit"),("RESPOND","Respond")],
                    max_length=20, verbose_name="Task Type",
                )),
                ("title", models.CharField(max_length=200, verbose_name="Title")),
                ("description", models.TextField(blank=True,
                                                  verbose_name="Description")),
                ("priority", models.CharField(
                    choices=[("HIGH","High"),("MEDIUM","Medium"),("LOW","Low")],
                    default="MEDIUM", max_length=10, verbose_name="Priority",
                )),
                ("status", models.CharField(
                    choices=[("PENDING","Pending"),("DONE","Done"),
                             ("CANCELLED","Cancelled"),("OVERDUE","Overdue")],
                    default="PENDING", max_length=20, verbose_name="Status",
                )),
                ("due_date", models.DateField(blank=True, null=True,
                                              verbose_name="Due Date")),
                ("completed_at", models.DateTimeField(blank=True, null=True,
                                                       verbose_name="Completed At")),
                ("notes", models.TextField(blank=True, verbose_name="Notes")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("assignee", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="workflow_tasks_assigned",
                    to=settings.AUTH_USER_MODEL,
                    verbose_name="Assignee",
                )),
                ("assignee_group", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="workflow_tasks",
                    to="auth.group",
                    verbose_name="Assignee Group",
                )),
                ("completed_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="workflow_tasks_completed",
                    to=settings.AUTH_USER_MODEL,
                    verbose_name="Completed By",
                )),
                ("created_by", models.ForeignKey(
                    blank=True, null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="workflow_tasks_created",
                    to=settings.AUTH_USER_MODEL,
                    verbose_name="Created By",
                )),
            ],
            options={"ordering": ["-priority","due_date","-created_at"],
                     "verbose_name": "Workflow Task",
                     "verbose_name_plural": "Workflow Tasks"},
        ),
        migrations.AddIndex(
            model_name="workflowtask",
            index=models.Index(fields=["entity_type","entity_id"],
                               name="wf_entity_idx"),
        ),
        migrations.AddIndex(
            model_name="workflowtask",
            index=models.Index(fields=["assignee","status"],
                               name="wf_assignee_status_idx"),
        ),
        migrations.AddIndex(
            model_name="workflowtask",
            index=models.Index(fields=["assignee_group","status"],
                               name="wf_group_status_idx"),
        ),
    ]
