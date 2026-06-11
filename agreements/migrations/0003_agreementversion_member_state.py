# Generated migration — adds member_state FK to AgreementVersion.
# nullable so existing rows remain valid; application logic requires it for new records.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('agreements', '0002_remove_msagreementacceptance_unique_ms_agreement_acceptance_and_more'),
        ('members', '0002_memberstate_agreement_status'),
    ]

    operations = [
        migrations.AlterField(
            model_name='agreementversion',
            name='version_id',
            field=models.CharField(
                editable=False,
                help_text='Auto-generated version ref (e.g. AGR-MS-KE-001-v1.0-2026)',
                max_length=50,
                unique=True,
            ),
        ),
        migrations.AddField(
            model_name='agreementversion',
            name='member_state',
            field=models.ForeignKey(
                blank=True,
                help_text='Member state this agreement is scoped to.',
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='agreement_versions',
                to='members.memberstate',
            ),
        ),
    ]
