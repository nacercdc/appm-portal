from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="FXRate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False)),
                ("from_currency", models.CharField(max_length=3)),
                ("to_currency",   models.CharField(max_length=3)),
                ("rate",          models.DecimalField(decimal_places=8, max_digits=16)),
                ("effective_date", models.DateField(default=django.utils.timezone.now)),
                ("created_at",    models.DateTimeField(auto_now_add=True)),
                ("entered_by", models.ForeignKey(
                    null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name="fx_rates_entered", to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={"ordering": ["-effective_date", "from_currency"],
                     "verbose_name": "FX Rate", "verbose_name_plural": "FX Rates"},
        ),
        migrations.AddIndex(
            model_name="fxrate",
            index=models.Index(fields=["from_currency", "to_currency", "effective_date"],
                               name="funding_fx_currency_idx"),
        ),
    ]
