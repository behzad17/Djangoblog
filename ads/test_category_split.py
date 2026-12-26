from importlib import import_module
from types import SimpleNamespace

from django.apps import apps
from django.db import connection
from django.test import TestCase

from ads.config.subcategories import SUBCATEGORIES
from ads.models import Ad, AdCategory


migration = import_module("ads.migrations.0032_split_arts_and_sports_categories")


class ArtsSportsSplitTests(TestCase):
    def test_move_reviewed_listings_and_preserve_unrelated_records(self):
        old = AdCategory.objects.get(slug="leisure")
        AdCategory.objects.filter(pk=old.pk).update(name="ورزش، هنر و سرگرمی")
        other = AdCategory.objects.create(slug="unrelated-service", name="Unrelated")
        samples = {
            "goteborgs-konstmuseum": (old, ""),
            "peyvand-service-leisure-45-20261006": (old, "arts"),
            "universeum-goteborg": (old, "arts"),
            "grona-lund-stockholm": (old, "arts"),
            "liseberg-goteborg": (old, "arts"),
            "nordic-wellness-folkets-park-malmo": (old, "sports"),
            "test-art-photo": (old, "photography"),
            "test-ambiguous-arts": (old, "arts"),
            "test-unrelated": (other, "arts"),
        }
        Ad.objects.bulk_create([
            Ad(slug=slug, title=slug, category=category, subcategory=subcategory)
            for slug, (category, subcategory) in samples.items()
        ])
        before = dict(Ad.objects.filter(slug__in=samples).values_list("slug", "pk"))

        # Safe to run again if an editor has already applied the split.
        for _ in range(2):
            migration.split_arts_and_sports(apps, SimpleNamespace(connection=connection))

        old.refresh_from_db()
        arts = AdCategory.objects.get(slug="arts-culture")
        self.assertEqual(old.name, "ورزش و سرگرمی")
        self.assertEqual(arts.name, "هنر و فرهنگ")
        expected = {
            **{slug: (arts.pk, sub) for slug, sub in migration.ARTS_LISTINGS.items()},
            **{slug: (old.pk, sub) for slug, sub in migration.RECREATION_LISTINGS.items()},
            "test-art-photo": (arts.pk, "photography"),
            "test-ambiguous-arts": (old.pk, ""),
            "test-unrelated": (other.pk, "arts"),
        }
        for ad in Ad.objects.filter(slug__in=samples):
            with self.subTest(slug=ad.slug):
                self.assertEqual(ad.pk, before[ad.slug])
                self.assertEqual((ad.category_id, ad.subcategory), expected[ad.slug])
                if ad.category_id in (old.pk, arts.pk) and ad.subcategory:
                    self.assertIn(ad.subcategory, SUBCATEGORIES[ad.category.slug])
