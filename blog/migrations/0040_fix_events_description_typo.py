from django.db import migrations
from django.db.models import F, Value
from django.db.models.functions import Replace


def fix_events_description_typo(apps, schema_editor):
    Category = apps.get_model('blog', 'Category')
    Category.objects.using(schema_editor.connection.alias).filter(
        slug='events-announcements',
        description__contains='هز آنچه',
    ).update(
        description=Replace(F('description'), Value('هز آنچه'), Value('هر آنچه')),
    )


class Migration(migrations.Migration):
    dependencies = [
        ('blog', '0039_my_event_preferences'),
    ]

    operations = [
        migrations.RunPython(fix_events_description_typo, migrations.RunPython.noop),
    ]
