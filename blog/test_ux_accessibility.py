"""Regression tests for the five-item Peyvand UX review (presentation)."""
import re
from django.test import TestCase
from django.urls import reverse
from blog.models import Category
from ads.tests import AdsTestMixin


class HomepageCardSemanticsTests(AdsTestMixin, TestCase):
    def test_mobile_and_desktop_cards_are_native_links_inside_list_items(self):
        ad = self._create_ad("ux-native-link", plan="pro", title="Native Link Test")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        page = response.content.decode()
        url = reverse("ads:ad_detail", args=[ad.slug])
        self.assertContains(response, 'class="homepage-pro-card-item" role="listitem"', count=2)
        cards = re.findall(r'<a\b[^>]*class="homepage-pro-card"[^>]*>', page)
        self.assertEqual(len(cards), 2)
        for card in cards:
            self.assertIn(f'href="{url}"', card)
            self.assertNotIn('role="listitem"', card)
        self.assertContains(response, "Native Link Test")


class HeroAndFooterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.events = Category.objects.create(slug="events-announcements", name="رویدادها", description="توضیحات رویداد")
        cls.other = Category.objects.create(slug="ux-other", name="سایر", description="توضیحات دسته")

    def test_description_panel_only_on_event_and_ask_me_hero(self):
        event = self.client.get(reverse("category_posts", args=[self.events.slug]))
        self.assertContains(event, 'class="category-hero-description mb-3 hero-description-panel"')
        self.assertContains(event, self.events.description)
        expert = self.client.get(reverse("ask_me"))
        self.assertContains(expert, 'class="hero-subtitle hero-description-panel"')
        other = self.client.get(reverse("category_posts", args=[self.other.slug]))
        self.assertNotContains(other, 'class="category-hero-description mb-3 hero-description-panel"')

    def test_desktop_and_mobile_footers_each_have_disclaimer_once(self):
        homepage = self.client.get(reverse("home"))
        sentence = "پیوند یک پلتفرم کاربر محور است و مطالب صرفا منعکس کننده نظرات نویسندگان آن است"
        # Both responsive footer variants are present in HTML but only one is
        # visible at each breakpoint. Previously desktop contained it twice.
        self.assertContains(homepage, sentence, count=2)
        self.assertContains(homepage, "سیاست حفظ حریم خصوصی")
        self.assertContains(homepage, "شرایط و قوانین")

    def test_footer_about_link_is_not_duplicated_on_desktop(self):
        homepage = self.client.get(reverse("home"))
        page = homepage.content.decode()
        desktop = page.split('<div class="footer-wide d-none d-md-block">', 1)[1]
        desktop_quick_links = desktop.split("لینک‌های سریع", 1)[1].split("</ul>", 1)[0]
        self.assertNotIn("درباره ما", desktop_quick_links)
        self.assertIn("درباره پیوند", desktop)
        self.assertIn(
            f'<a href="{reverse("about")}" class="footer-wide-about-link">درباره ما</a>',
            desktop,
        )
        mobile = page.split('<div class="footer-mobile d-md-none">', 1)[1]
        mobile_quick_links = mobile.split("لینک‌های سریع", 1)[1].split("</ul>", 1)[0]
        # Mobile has no separate about card, so its only about link stays.
        self.assertIn(f'<a href="{reverse("about")}">درباره ما</a>', mobile_quick_links)
        self.assertIn("تبلیغات در پیوند", desktop_quick_links)
        self.assertIn("شرایط و قوانین", desktop_quick_links)
