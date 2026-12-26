from datetime import timedelta
from importlib import import_module
from types import SimpleNamespace

from django.apps import apps
from django.db import connection
from django.contrib.auth.models import User
from django.test import TestCase

from ads.commercial_time import sweden_today
from ads.models import Ad, AdCategory, AdvertisingOrder, AdvertisingPackage
from ads.selectors.visibility import list_publicly_visible_pro_ads
from ads.tests import AdsTestMixin


migration = import_module("ads.migrations.0037_rebalance_legacy_pro")


class LegacyProRebalanceTests(AdsTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.editor = User.objects.create_user(username="BJBenny")

    def legacy(self, slug, **kwargs):
        return self._create_ad(slug, plan="pro", owner=self.editor, **kwargs)

    def plan(self):
        return migration.plan_rebalance(apps, connection.alias, today=sweden_today())

    def apply(self):
        migration.rebalance_legacy_pro(apps, SimpleNamespace(connection=connection))

    def test_selects_30_percent_across_categories_and_preserves_information(self):
        second = AdCategory.objects.create(name="Second", slug="rebalance-second")
        third = AdCategory.objects.create(name="Third", slug="rebalance-third")
        best = [
            self.legacy(f"best-{i}", category=cat, short_description="Business information",
                        phone="0701234567", address="Visiting address", website_url="https://example.com")
            for i, cat in enumerate([self.category, second, third])
        ]
        other = [self.legacy(f"less-complete-{i}") for i in range(7)]
        free = self._create_ad("unchanged-free", plan="free")
        existing = self.legacy("already-editorial", is_editorial=True)
        plan = self.plan()
        self.assertEqual(plan["total"], 10)
        self.assertEqual(plan["target"], 3)
        self.assertEqual(set(plan["keep"]), {ad.pk for ad in best})
        self.assertEqual(set(plan["convert"]), {ad.pk for ad in other})
        self.apply()
        self.assertEqual(list_publicly_visible_pro_ads().count(), 3)
        for ad in other:
            ad.refresh_from_db()
            self.assertTrue(ad.is_editorial)
            self.assertEqual(ad.plan, "pro")
            self.assertTrue(ad.has_full_details)
            self.assertEqual(ad.target_url, "https://example.com")
            self.assertEqual(ad.image.public_id, "test/ad-image")
        free.refresh_from_db()
        existing.refresh_from_db()
        self.assertEqual(free.plan, "free")
        self.assertTrue(existing.is_editorial)

    def test_protects_paid_featured_other_owners_and_orders_even_above_target(self):
        featured = self.legacy("featured-protected", is_featured=True)
        paid = self.legacy("paid-protected", pro_until=sweden_today()+timedelta(days=30))
        external_owner = self._create_ad("different-owner", plan="pro")
        ordered = self.legacy("order-protected")
        package = AdvertisingPackage.objects.create(kind="pro", period="Test", price=100)
        AdvertisingOrder.objects.create(user=self.owner, package=package, ad=ordered,
                                        package_label="Pro", quoted_price="100",
                                        contact_email="owner@test.com", status="confirmed")
        other = [self.legacy(f"candidate-{i}") for i in range(6)]
        plan = self.plan()
        self.assertEqual(plan["target"], 3)
        self.assertEqual(set(plan["keep"]), {featured.pk, paid.pk, external_owner.pk, ordered.pk})
        self.assertEqual(set(plan["convert"]), {ad.pk for ad in other})
        self.apply()
        self.assertEqual(list_publicly_visible_pro_ads().count(), 4)

    def test_future_expired_hidden_and_unapproved_ads_are_untouched(self):
        future = self.legacy("future-pro", start_date=sweden_today()+timedelta(days=1))
        expired = self.legacy("expired-pro", pro_until=sweden_today()-timedelta(days=1))
        hidden = self.legacy("hidden-pro", is_active=False)
        pending = self.legacy("pending-pro", is_approved=False)
        self.assertEqual(self.plan()["total"], 0)
        self.apply()
        for ad in (future, expired, hidden, pending):
            ad.refresh_from_db()
            self.assertFalse(ad.is_editorial)
