from django.db import migrations


# These listings have been reviewed in the existing directory.
ARTS_LISTINGS = {
    "goteborgs-konstmuseum": "museums-galleries",
    "peyvand-service-leisure-45-20261006": "performing-arts",
}
RECREATION_LISTINGS = {
    "universeum-goteborg": "family-entertainment",
    "grona-lund-stockholm": "family-entertainment",
    "liseberg-goteborg": "family-entertainment",
    "nordic-wellness-folkets-park-malmo": "sports",
}

SPORTS_NAME = "ورزش و سرگرمی"
SPORTS_DESCRIPTION = "باشگاه‌های ورزشی، مربیگری، استخر، شهربازی و فعالیت‌های تفریحی خانوادگی"
ARTS_NAME = "هنر و فرهنگ"
ARTS_DESCRIPTION = "نقاشی، موسیقی، تئاتر، عکاسی، موزه‌ها، گالری‌ها و فعالیت‌ها و آموزش‌های هنری و فرهنگی"


def split_arts_and_sports(apps, schema_editor):
    database = schema_editor.connection.alias
    categories = apps.get_model("ads", "AdCategory").objects.using(database)
    ads = apps.get_model("ads", "Ad").objects.using(database)

    # Keep the existing leisure slug and PK so existing category links still work.
    leisure, _ = categories.get_or_create(
        slug="leisure",
        defaults={"name": SPORTS_NAME, "description": SPORTS_DESCRIPTION, "display_order": 80},
    )
    categories.filter(pk=leisure.pk).update(
        name=SPORTS_NAME, description=SPORTS_DESCRIPTION,
    )
    arts, _ = categories.get_or_create(
        slug="arts-culture",
        defaults={
            "name": ARTS_NAME,
            "description": ARTS_DESCRIPTION,
            "display_order": leisure.display_order,
        },
    )

    # Only update listings still in the old category; preserve links, ownership,
    # publication status, and any listing already moved by an editor.
    original = ads.filter(category_id=leisure.pk)
    for slug, subcategory in ARTS_LISTINGS.items():
        original.filter(slug=slug).update(category_id=arts.pk, subcategory=subcategory)
    for slug, subcategory in RECREATION_LISTINGS.items():
        original.filter(slug=slug).update(subcategory=subcategory)

    # Photography is an unambiguous artistic service. The old "arts" option
    # mixed arts with entertainment, so do not guess for unseen listings.
    original.filter(subcategory="photography").update(category_id=arts.pk)
    original.filter(subcategory="arts").update(subcategory="")


class Migration(migrations.Migration):
    dependencies = [("ads", "0031_seed_advertising_packages")]
    operations = [migrations.RunPython(split_arts_and_sports, migrations.RunPython.noop)]
