from django.db import migrations
from django.db.models import F


SLUG = "iran-services"
NAME = "امور و خدمات ایران"
DESCRIPTION = (
    "خدمات مورد نیاز ایرانیان خارج از کشور در ارتباط با ایران؛ از امور کنسولی، حقوقی و ترجمه "
    "تا مسکن، سفر، ارسال بار، خدمات مالی و ارزی مجاز، بیمه، بازنشستگی، خانواده و آموزش."
)


def add_iran_services_category(apps, schema_editor):
    categories = apps.get_model("ads", "AdCategory").objects.using(
        schema_editor.connection.alias
    )
    others = categories.exclude(slug=SLUG)
    # Reserve the first slot without changing the order of existing categories.
    # Shift the entire existing sequence only if slot zero is already occupied.
    if others.filter(display_order=0).exists():
        others.update(display_order=F("display_order") + 1)

    categories.update_or_create(
        slug=SLUG,
        defaults={"name": NAME, "description": DESCRIPTION, "display_order": 0},
    )


class Migration(migrations.Migration):
    dependencies = [("ads", "0033_detach_legacy_sports_cover")]
    operations = [
        migrations.RunPython(add_iran_services_category, migrations.RunPython.noop),
    ]
