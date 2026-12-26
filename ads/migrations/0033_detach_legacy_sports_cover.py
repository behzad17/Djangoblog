from django.db import migrations


# The old combined leisure category still points to this Cloudinary photo,
# which takes precedence over the new static sports-recreation.webp cover.
# Only detach that observed legacy reference; do not delete the cloud asset
# or override any newer image an editor might have uploaded.
LEGACY_IMAGE_ID = "hpkjlep7c8agddu6dgyr"


def detach_legacy_sports_cover(apps, schema_editor):
    AdCategory = apps.get_model("ads", "AdCategory")
    AdCategory.objects.using(schema_editor.connection.alias).filter(
        slug="leisure", image__contains=LEGACY_IMAGE_ID,
    ).update(image=None)


class Migration(migrations.Migration):
    dependencies = [("ads", "0032_split_arts_and_sports_categories")]
    operations = [
        migrations.RunPython(detach_legacy_sports_cover, migrations.RunPython.noop),
    ]
