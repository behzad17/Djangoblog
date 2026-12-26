from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from ads.homepage_pro_ads import (
    HOMEPAGE_PRO_ROTATION_SECONDS,
    get_homepage_pro_ads,
)
from ads.tests import AdsTestMixin


class GetHomepageProAdsTests(AdsTestMixin, TestCase):
    def _create_pro_ad(self, slug, **kwargs):
        return self._create_ad(slug, plan="pro", **kwargs)

    def test_returns_empty_when_no_visible_pro_ads(self):
        self.assertEqual(get_homepage_pro_ads(), [])

    def test_returns_all_pro_ads_when_twelve_or_fewer(self):
        ads = [
            self._create_pro_ad(f"pro-{index}", title=f"Pro {index}")
            for index in range(12)
        ]
        result = get_homepage_pro_ads()
        self.assertEqual(len(result), 12)
        self.assertEqual([ad.id for ad in result], [ad.id for ad in reversed(ads)])

    def test_returns_all_when_fewer_than_twelve(self):
        ad = self._create_pro_ad("only-pro", title="Only Pro")
        result = get_homepage_pro_ads()
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].id, ad.id)

    def test_excludes_inactive_and_non_pro_ads(self):
        self._create_pro_ad("visible-pro")
        self._create_pro_ad("inactive-pro", is_active=False)
        self._create_ad("free-ad", plan="free")
        result = get_homepage_pro_ads()
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].slug, "visible-pro")

    def test_six_featured_and_six_rotating(self):
        featured = [self._create_pro_ad(f"featured-{i}", is_featured=True, featured_priority=i+1) for i in range(6)]
        for i in range(16):
            self._create_pro_ad(f"ordinary-{i}")
        self._create_pro_ad("editorial", is_editorial=True)
        self._create_pro_ad("expired", pro_until=timezone.localdate()-timedelta(days=1))
        result = get_homepage_pro_ads()
        self.assertEqual(len(result), 12)
        self.assertEqual([ad.pk for ad in result[:6]], [ad.pk for ad in featured])
        self.assertEqual(len({ad.pk for ad in result}), 12)
        self.assertNotIn("editorial", [ad.slug for ad in result])
        self.assertNotIn("expired", [ad.slug for ad in result])

    def test_sweden_rotation_boundaries(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        from ads.homepage_pro_ads import rotation_bucket
        sweden = ZoneInfo("Europe/Stockholm")
        for month in (1, 7):
            for hour in (2, 14):
                boundary = datetime(2026, month, 5, hour, tzinfo=sweden)
                self.assertEqual(rotation_bucket(boundary), rotation_bucket(boundary-timedelta(minutes=1))+1)

    def test_rotation_is_stable_within_bucket(self):
        for index in range(16):
            self._create_pro_ad(f"pro-{index}")

        first = [ad.id for ad in get_homepage_pro_ads()]
        second = [ad.id for ad in get_homepage_pro_ads()]
        self.assertEqual(first, second)

    def test_rotation_changes_after_bucket(self):
        for index in range(16):
            self._create_pro_ad(f"pro-{index}")

        base_time = timezone.now()
        with patch("ads.homepage_pro_ads.timezone.now") as mock_now:
            mock_now.return_value = base_time
            first = [ad.id for ad in get_homepage_pro_ads()]

            mock_now.return_value = base_time + timedelta(
                seconds=HOMEPAGE_PRO_ROTATION_SECONDS + 1
            )
            second = [ad.id for ad in get_homepage_pro_ads()]

        self.assertEqual(len(first), 12)
        self.assertEqual(len(second), 12)
        self.assertNotEqual(first, second)


class HomepageProAdsTemplateTests(AdsTestMixin, TestCase):
    def test_homepage_renders_twelve_ads_in_each_placement(self):
        for index in range(16):
            self._create_ad(f"homepage-pro-{index}", plan="pro")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["homepage_pro_ads"]), 12)
        self.assertContains(response, 'class="homepage-pro-card"', count=24)

    def test_homepage_renders_section_when_pro_ads_exist(self):
        self._create_ad("homepage-pro", plan="pro", title="Homepage Pro Ad")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="homepage-pro-ads-section"', count=2)
        self.assertContains(response, "Homepage Pro Ad")
        self.assertContains(response, 'class="homepage-pro-card"', count=2)

    def test_homepage_hides_section_when_no_pro_ads(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "homepage-pro-ads-section")

    def test_mobile_and_desktop_placements_both_present(self):
        self._create_ad("placement-pro", plan="pro", title="Placement Pro")
        response = self.client.get(reverse("home"))
        content = response.content.decode()
        self.assertEqual(content.count('class="homepage-pro-ads-section"'), 2)
        self.assertIn('class="d-md-none"', content)
        self.assertIn('class="d-none d-md-block"', content)


    def test_only_featured_ads_have_badges_on_homepage(self):
        self._create_ad("featured-home-badge", plan="pro", is_featured=True)
        self._create_ad("ordinary-home-no-badge", plan="pro")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="homepage-pro-card"', count=4)
        self.assertContains(response, 'class="homepage-pro-card__badge homepage-pro-card__badge--featured"', count=2)
        self.assertContains(response, 'class="homepage-pro-card__badge', count=2)
        self.assertContains(response, '<span class="visually-hidden">آگهی ویژه</span>', count=2)
