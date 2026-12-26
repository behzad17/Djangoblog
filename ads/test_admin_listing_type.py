from datetime import timedelta

from django.contrib import admin
from django.forms import modelform_factory
from django.test import RequestFactory, TestCase
from django.utils import timezone

from ads.admin import AdAdmin, AdAdminForm, ListingTypeFilter
from ads.commercial_time import sweden_today
from ads.models import Ad
from ads.selectors.visibility import list_publicly_visible_pro_ads
from ads.tests import AdsTestMixin


class AdminListingTypeTests(AdsTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.form_class = modelform_factory(
            Ad, form=AdAdminForm,
            fields=("listing_type", "pro_until", "is_featured",
                    "featured_from", "featured_until", "featured_priority"),
        )
        self.admin = AdAdmin(Ad, admin.site)

    def test_editorial_appears_as_its_own_choice(self):
        ad = self._create_ad("editorial", plan="pro", is_editorial=True, address="")
        form = self.form_class(instance=ad)
        self.assertEqual(form.initial["listing_type"], "editorial")
        self.assertEqual(set(dict(form.fields["listing_type"].choices)), {"free", "pro", "editorial"})
        self.assertNotIn("is_editorial", form.fields)
        self.assertEqual(self.admin.display_listing_type(ad), "معرفی مستقل پیوند")

    def test_editorial_to_pro_requires_expiry_and_clears_editorial_flag(self):
        ad = self._create_ad("editorial-upgrade", plan="pro", is_editorial=True, address="")
        form = self.form_class({"listing_type": "pro"}, instance=ad)
        self.assertFalse(form.is_valid())
        self.assertIn("pro_until", form.errors)
        form = self.form_class({
            "listing_type": "pro",
            "pro_until": (sweden_today() + timedelta(days=30)).isoformat(),
        }, instance=ad)
        self.assertTrue(form.is_valid(), form.errors)
        saved = form.save()
        self.assertFalse(saved.is_editorial)
        self.assertTrue(saved.is_paid_pro)
        self.assertIsNotNone(saved.pro_started_at)
        self.assertTrue(list_publicly_visible_pro_ads().filter(pk=saved.pk).exists())

    def test_editorial_to_featured_pro(self):
        ad = self._create_ad("editorial-featured", plan="pro", is_editorial=True, address="")
        form = self.form_class({
            "listing_type": "pro",
            "pro_until": (sweden_today() + timedelta(days=30)).isoformat(),
            "is_featured": "on",
            "featured_from": (timezone.now() - timedelta(minutes=5)).isoformat(),
            "featured_until": (timezone.now() + timedelta(days=7)).isoformat(),
            "featured_priority": 1,
        }, instance=ad)
        self.assertTrue(form.is_valid(), form.errors)
        saved = form.save()
        self.assertTrue(saved.is_currently_featured())
        self.assertFalse(saved.is_editorial)

    def test_pro_to_editorial_preserves_listing_and_clears_paid_terms(self):
        ad = self._create_ad("pro-to-editorial", plan="pro", address="",
                             pro_until=sweden_today() + timedelta(days=30))
        form = self.form_class({"listing_type": "editorial"}, instance=ad)
        self.assertTrue(form.is_valid(), form.errors)
        saved = form.save(commit=False)
        saved.save()
        self.assertEqual(saved.pk, ad.pk)
        self.assertTrue(saved.is_editorial)
        self.assertTrue(saved.has_full_details)
        self.assertFalse(saved.is_paid_pro)
        self.assertIsNone(saved.pro_until)
        self.assertIsNone(saved.pro_started_at)
        self.assertFalse(list_publicly_visible_pro_ads().filter(pk=saved.pk).exists())

    def test_filter_distinguishes_editorial_pro_and_free(self):
        editorial = self._create_ad("filter-editorial", plan="pro", is_editorial=True)
        pro = self._create_ad("filter-pro", plan="pro")
        free = self._create_ad("filter-free", plan="free")
        expired = self._create_ad("filter-expired", plan="pro", pro_until=sweden_today()-timedelta(days=1))
        request = RequestFactory().get("/")
        for kind, expected in {
            "editorial": {editorial.pk},
            "pro": {pro.pk},
            "free": {free.pk, expired.pk},
        }.items():
            filt = ListingTypeFilter(request, {"listing_type": kind}, Ad, self.admin)
            self.assertEqual(set(filt.queryset(request, Ad.objects.all()).values_list("pk", flat=True)), expected)
