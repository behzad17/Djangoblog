"""Add the five owner-requested useful-link topic directories.

Data driven: existing homepage and directory views discover active categories.
No existing category or link is changed; rollback is deliberately non-destructive.
"""

from django.db import migrations
from django.db.models import Max


CATEGORIES = [
    ('work-rights', 'Jobs & Employment Rights', 'کاریابی و حقوق کار', 'bi-briefcase',
     'منابع کاریابی، اتحادیه‌های صنفی، بیمه بیکاری، قراردادها و حقوق شغلی در سوئد.'),
    ('transport-driving', 'Transport & Driving Licence', 'حمل‌ونقل و گواهینامه', 'bi-bus-front',
     'حمل‌ونقل عمومی، برنامه‌ریزی سفر، گواهینامه و اطلاعات رسمی خودرو در سوئد.'),
    ('consumer-legal', 'Consumer Rights & Legal Advice', 'حقوق مصرف‌کننده و مشاوره حقوقی', 'bi-shield-check',
     'حقوق مصرف‌کننده، ثبت اعتراض، مشاوره حقوقی، مراجع شکایت و پیگیری اختلاف‌ها.'),
    ('business-startup', 'Entrepreneurship & Company Registration', 'کارآفرینی و ثبت شرکت', 'bi-building-add',
     'راهنمای راه‌اندازی کسب‌وکار، ثبت شرکت، مالیات، حسابداری، مجوزها و حمایت مالی.'),
    ('culture-leisure', 'Culture, Arts & Leisure', 'فرهنگ، هنر و اوقات فراغت', 'bi-palette',
     'کتابخانه‌ها، موزه‌ها، هنرهای نمایشی، ورزش، طبیعت‌گردی و فعالیت‌های فرهنگی و خانوادگی.'),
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
    dependencies = [('related_links', '0010_replace_public_figures_with_housing')]
    operations = [migrations.RunPython(add_categories, migrations.RunPython.noop)]
