from importlib import import_module
from types import SimpleNamespace

from django.apps import apps
from django.db import connection
from django.test import TestCase
from django.urls import reverse

from ads.config.subcategories import SUBCATEGORIES
from ads.forms import ad_subcategory_field
from ads.models import AdCategory


migration = import_module("ads.migrations.0034_add_iran_services_category")


class IranServicesCategoryTests(TestCase):
    def test_category_exists_first_and_all_ten_subcategories_are_selectable(self):
        category = AdCategory.objects.get(slug="iran-services")
        self.assertEqual(category.name, "امور و خدمات ایران")
        self.assertEqual(category.display_order, 0)
        self.assertEqual(len(SUBCATEGORIES[category.slug]), 10)
        groups = dict(ad_subcategory_field().choices)
        self.assertEqual(dict(groups[category.name]), SUBCATEGORIES[category.slug])

        response = self.client.get(reverse("ads:ads_home"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["categories"][0].slug, category.slug)
        self.assertContains(response, reverse("ads:ads_by_category", args=[category.slug]))

    def test_reserving_first_slot_preserves_existing_order_and_is_idempotent(self):
        AdCategory.objects.create(slug="order-test-zero", name="Order zero", display_order=0)
        AdCategory.objects.create(slug="order-test-next", name="Order next", display_order=1)
        others = AdCategory.objects.exclude(slug="iran-services").order_by("display_order", "name")
        previous_order = list(others.values_list("pk", flat=True))
        before = dict(others.values_list("pk", "display_order"))

        for _ in range(2):
            migration.add_iran_services_category(apps, SimpleNamespace(connection=connection))

        self.assertEqual(list(others.values_list("pk", flat=True)), previous_order)
        self.assertEqual(dict(others.values_list("pk", "display_order")),
                         {pk: order + 1 for pk, order in before.items()})
        self.assertEqual(AdCategory.objects.order_by("display_order", "name").first().slug,
                         "iran-services")
