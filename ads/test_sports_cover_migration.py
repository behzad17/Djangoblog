from importlib import import_module

from django.apps import apps
from django.db import connection
from django.test import TestCase
from django.templatetags.static import static
from types import SimpleNamespace

from ads.models import AdCategory
from ads.templatetags.ads_extras import category_slider_image_src


migration = import_module("ads.migrations.0033_detach_legacy_sports_cover")


class SportsCoverMigrationTests(TestCase):
    def test_only_observed_legacy_reference_is_detached(self):
        sports = AdCategory.objects.get(slug="leisure")
        old_image = "image/upload/v1781388442/hpkjlep7c8agddu6dgyr.jpg"
        AdCategory.objects.filter(pk=sports.pk).update(image=old_image)
        other = AdCategory.objects.create(slug="cover-test-other", name="Cover test")
        AdCategory.objects.filter(pk=other.pk).update(image=old_image)

        migration.detach_legacy_sports_cover(apps, SimpleNamespace(connection=connection))
        sports.refresh_from_db()
        other.refresh_from_db()
        self.assertFalse(sports.image)
        self.assertTrue(other.image)
        self.assertEqual(
            category_slider_image_src(sports),
            static("images/ads-categories/sports-recreation.webp"),
        )

        AdCategory.objects.filter(pk=sports.pk).update(
            image="image/upload/v1781388443/new-editor-cover.jpg",
        )
        migration.detach_legacy_sports_cover(apps, SimpleNamespace(connection=connection))
        sports.refresh_from_db()
        self.assertTrue(sports.image)
        self.assertIn("new-editor-cover", sports.image.public_id)
