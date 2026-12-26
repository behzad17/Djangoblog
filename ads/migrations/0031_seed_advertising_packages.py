from django.db import migrations


# Owner-supplied tariff sheet, prices in SEK including VAT.
PACKAGES = [
    ('free', 'آگهی رایگان', 0, None, 10),
    ('pro', 'یک ماه', 149, None, 20),
    ('pro', 'سه ماه', 399, None, 21),
    ('pro', 'شش ماه', 699, None, 22),
    ('banner', 'یک ماه', 799, None, 30),
    ('banner', 'سه ماه', 2200, None, 31),
    ('top', '۱۴ روز', 999, None, 40),
    ('top', 'یک ماه', 1899, None, 41),
    ('sponsored', 'بسته به حجم تبلیغ', 799, 1799, 50),
]


def seed(apps, schema_editor):
    package = apps.get_model('ads', 'AdvertisingPackage')
    for kind, period, price, max_price, sort_order in PACKAGES:
        package.objects.using(schema_editor.connection.alias).get_or_create(kind=kind, period=period, defaults={'price': price, 'max_price': max_price, 'sort_order': sort_order})


class Migration(migrations.Migration):
    dependencies = [('ads', '0030_advertising_catalogue')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
