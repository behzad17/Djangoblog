from types import SimpleNamespace

from django.contrib.staticfiles import finders
from django.test import SimpleTestCase
from django.templatetags.static import static

from ads.templatetags.ads_extras import category_image_path, category_slider_image_src


class DirectoryCategoryImageTests(SimpleTestCase):
    def test_curated_categories_have_distinct_existing_covers(self):
        expected = {
            "iran-services": "iran-services.webp",
            "economi": "financial-services.webp",
            "social-zendegi": "administrative-services.webp",
            "work-services": "home-construction.webp",
            "vehicles-repair": "vehicles-repair.webp",
            "transport-moving": "transport-moving.webp",
            "shops-shopping": "shops-shopping.webp",
            "travel-accommodation": "travel-accommodation.webp",
            "housing-real-estate": "housing-real-estate.webp",
            "child-family-services": "child-family-services.webp",
            "pet-services": "pet-services.webp",
            "nightlife": "nightlife.webp",
            "celebration-services": "celebration-services.webp",
            "leisure": "sports-recreation.webp",
            "arts-culture": "arts-culture.webp",
            "mozsh-zbn-o-dr": "education-services.webp",
            "fnor-o-khdmt-dgtl": "web-development.webp",
            "ngmnh-o-rohh": "community-associations.webp",
        }
        paths = []
        for slug, filename in expected.items():
            with self.subTest(slug=slug):
                category = SimpleNamespace(slug=slug, name="", image=None)
                path = f"images/ads-categories/{filename}"
                self.assertEqual(category_image_path(category), path)
                self.assertEqual(category_slider_image_src(category), static(path))
                self.assertIsNotNone(finders.find(path))
                paths.append(path)
        self.assertEqual(len(set(paths)), len(expected))

    def test_explicit_category_upload_remains_authoritative(self):
        category = SimpleNamespace(
            slug="pet-services", name="", image=SimpleNamespace(url="https://example.com/pet.webp")
        )
        self.assertEqual(category_slider_image_src(category), category.image.url)
