from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("blog", "0040_fix_events_description_typo"),
    ]

    operations = [
        migrations.AddField(
            model_name="userprofile",
            name="terms_accepted_version",
            field=models.CharField(blank=True, default="", max_length=32),
        ),
        migrations.AddField(
            model_name="userprofile",
            name="terms_accepted_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
