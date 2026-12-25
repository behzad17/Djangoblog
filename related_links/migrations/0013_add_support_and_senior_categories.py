"""Add the owner-requested volunteer, social support and senior directories.

The directory discovers active categories from the database. Existing categories
and links are unchanged; rollback is deliberately non-destructive.
"""

from django.db import migrations
from django.db.models import Max


CATEGORIES = [
    ('volunteer-associations', 'Volunteering & Associations', 'فعالیت داوطلبانه و انجمن‌ها', 'bi-people',
     'فرصت‌های داوطلبی، انجمن‌ها و سازمان‌های غیرانتفاعی، مشارکت اجتماعی و راهنمای تشکیل انجمن.'),
    ('social-support', 'Social Support & Services', 'خدمات حمایتی و اجتماعی', 'bi-heart',
     'خدمات اجتماعی و حمایتی، کمک‌های اضطراری، حمایت از خانواده و راه‌های دسترسی به مشاوره در سوئد.'),
    ('retirement-seniors', 'Retirement & Senior Life', 'بازنشستگی و زندگی سالمندان', 'bi-person-heart',
     'برنامه‌ریزی بازنشستگی، کمک‌هزینه‌ها، مراقبت سالمندان و فعالیت‌های اجتماعی در دوران سالمندی.'),
]


def add_categories(apps, schema_editor):
    Category = apps.get_model('related_links', 'UsefulLinkCategory')
    categories = Category.objects.using(schema_editor.connection.alias)
    order = categories.aggregate(highest=Max('display_order'))['highest'] or 0
    for slug, name_en, name_fa, icon, description in CATEGORIES:
        _, created = categories.get_or_create(
            slug=slug,
            defaults={
                'name_en': name_en, 'name_fa': name_fa, 'icon': icon,
                'description': description, 'display_order': order + 1,
                'is_active': True,
            },
        )
        if created:
            order += 1


class Migration(migrations.Migration):
    dependencies = [('related_links', '0012_seed_life_resource_links')]
    operations = [migrations.RunPython(add_categories, migrations.RunPython.noop)]
