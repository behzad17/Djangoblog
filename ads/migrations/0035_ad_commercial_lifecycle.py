from django.db import migrations, models
from django.db.models import Q

def classify_editorial(apps, schema_editor):
    Ad = apps.get_model("ads", "Ad")
    Ad.objects.filter(category__slug="iran-services", owner__username="BJBenny").filter(
        Q(slug__startswith="iran-service-") | Q(slug="sfrt-iran-service-iran-embassy")
    ).update(is_editorial=True, is_featured=False)

def create_featured_enquiry(apps, schema_editor):
    Package = apps.get_model("ads", "AdvertisingPackage")
    Package.objects.get_or_create(kind="featured", defaults={"period": "مدت و تعرفه پس از هماهنگی", "price": 0, "active": True, "sort_order": 40})

class Migration(migrations.Migration):
    dependencies = [("ads", "0034_add_iran_services_category")]
    operations = [
        migrations.AddField("ad", "is_editorial", models.BooleanField(default=False, verbose_name="معرفی مستقل پیوند")),
        migrations.AddField("ad", "pro_until", models.DateField(null=True, blank=True, help_text="Last day of Pro benefits; publication dates are independent.")),
        migrations.AddField("ad", "pro_started_at", models.DateTimeField(null=True, blank=True)),
        migrations.AddField("ad", "featured_from", models.DateTimeField(null=True, blank=True)),
        migrations.AddField("ad", "last_reviewed_at", models.DateTimeField(null=True, blank=True)),
        migrations.AlterField("advertisingpackage", "kind", models.CharField(max_length=16, verbose_name="نوع تبلیغ", choices=[("free", "آگهی رایگان"), ("pro", "آگهی حرفه‌ای"), ("featured", "آگهی ویژه"), ("banner", "بنر ریسپانسیو"), ("top", "بنر ویژه بالای صفحه"), ("sponsored", "تبلیغات ویژه و اسپانسری")])),
        migrations.RunPython(classify_editorial, migrations.RunPython.noop),
        migrations.RunPython(create_featured_enquiry, migrations.RunPython.noop),
    ]
