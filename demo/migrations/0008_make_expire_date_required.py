# Generated manually

from django.db import migrations, models
import django.utils.timezone
from datetime import timedelta


class Migration(migrations.Migration):

    dependencies = [
        ('demo', '0007_inventory'),
    ]

    operations = [
        # First, populate existing NULL values with a default date (1 year from now)
        migrations.RunSQL(
            "UPDATE demo_inventory SET expire_date = '%s' WHERE expire_date IS NULL" % str(django.utils.timezone.now().date() + timedelta(days=365)),
            reverse_sql=migrations.RunSQL.noop
        ),
        
        # Then alter the field to be non-nullable
        migrations.AlterField(
            model_name='inventory',
            name='expire_date',
            field=models.DateField(help_text='Expiration date (required)'),
        ),
    ]
