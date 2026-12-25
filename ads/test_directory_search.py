from django.test import TestCase
from django.urls import reverse

from .models import Ad, AdCategory


class DirectorySearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        home = AdCategory.objects.create(slug="work-services", name="خانه و ساختمان")
        vehicles = AdCategory.objects.get(slug="vehicles-repair")
        Ad.objects.bulk_create([
            Ad(category=home, title="Fix Clean", slug="directory-fix-clean", subcategory="cleaning",
               city="Göteborg", plan="pro", is_active=True, is_approved=True,
               phone="031-21 37 00", address="Testvägen 12, Göteborg",
               target_url="https://example.com/approved", url_approved=True,
               website_url="https://example.com/unapproved"),
            Ad(category=vehicles, title="Auto City", slug="directory-auto-city", subcategory="car-repair",
               city="گوتنبرگ / Mölndal", plan="free", is_active=True, is_approved=True,
               target_url="https://example.com/auto", url_approved=True),
            Ad(category=home, title="Other Clean", slug="directory-other-clean", subcategory="cleaning",
               city="Stockholm", plan="pro", is_active=True, is_approved=True),
            Ad(category=home, title="Hidden Clean", slug="directory-hidden-clean", subcategory="cleaning",
               city="Göteborg", plan="pro", is_active=True, is_approved=False),
        ])

    def test_compact_search_panel_preserves_accessible_fields_and_action(self):
        url = reverse("ads:ads_home")
        response = self.client.get(url, {"q": "نظافت", "city": "Göteborg"})
        self.assertContains(response, "css/components/directory-search-panel.css")
        self.assertContains(response, 'aria-labelledby="directory-search-heading"')
        self.assertContains(response, f'action="{url}"')
        self.assertContains(response, 'id="directory-query" name="q"')
        self.assertContains(response, 'id="directory-city" name="city"')
        self.assertContains(response, 'list="directory-cities"')
        self.assertContains(response, 'value="نظافت"')
        self.assertContains(response, 'value="Göteborg"')
        self.assertContains(response, "Fix Clean")

    def test_category_filters_reuse_compact_panel_and_preserve_parameters(self):
        url = reverse("ads:ads_by_category", args=["work-services"])
        response = self.client.get(url, {"subcategory": "cleaning", "city": "Göteborg", "sort": "oldest"})
        self.assertContains(response, "css/components/directory-search-panel.css")
        self.assertContains(response, f'action="{url}"')
        self.assertContains(response, 'aria-labelledby="category-filter-heading"')
        self.assertContains(response, 'directory-search-grid--ad-category has-subcategories')
        self.assertContains(response, 'name="city"')
        self.assertContains(response, 'name="sort"')
        self.assertContains(response, 'name="subcategory"')
        self.assertContains(response, f'href="{url}?sort=oldest"')
        self.assertContains(response, "پاک کردن فیلترها")
        self.assertEqual([ad.title for ad in response.context["ads"]], ["Fix Clean"])

    def test_category_without_subcategories_has_no_extra_filter(self):
        category = AdCategory.objects.create(slug="test-no-subcategories", name="Test directory")
        response = self.client.get(reverse("ads:ads_by_category", args=[category.slug]))
        self.assertContains(response, "directory-search-grid--ad-category")
        self.assertNotContains(response, "has-subcategories")
        self.assertNotContains(response, 'name="subcategory"')
        self.assertNotContains(response, "پاک کردن فیلترها")
        self.assertContains(response, 'name="city"')
        self.assertContains(response, 'name="sort"')

    def test_search_service_and_city_with_persian_spelling(self):
        response = self.client.get(reverse("ads:ads_home"), {"q": "نظافت", "city": "گوتنبرگ"})
        self.assertContains(response, "Fix Clean")
        self.assertContains(response, "مشاهده جزئیات")
        self.assertContains(response, "خانه و ساختمان · نظافت")
        self.assertNotContains(response, "Other Clean")
        self.assertNotContains(response, "Hidden Clean")
        self.assertNotContains(response, "Auto City")

    def test_city_matches_both_spellings_across_categories(self):
        response = self.client.get(reverse("ads:ads_home"), {"city": "Goteborg"})
        self.assertContains(response, "Fix Clean")
        self.assertContains(response, "Auto City")
        self.assertContains(response, "تعمیرگاه · سرویس و تعمیر خودرو")
        self.assertContains(response, "https://example.com/auto")
        free_detail = reverse("ads:ad_detail", args=["directory-auto-city"])
        self.assertNotContains(response, free_detail)
        free_ad = Ad.objects.get(slug="directory-auto-city")
        self.assertRedirects(self.client.get(free_detail), free_ad.get_public_url())

    def test_search_business_by_name(self):
        response = self.client.get(reverse("ads:ads_home"), {"q": "fix clean"})
        self.assertContains(response, "Fix Clean")
        self.assertNotContains(response, "Other Clean")

    def test_detail_contact_actions_respect_website_approval(self):
        response = self.client.get(reverse("ads:ad_detail", args=["directory-fix-clean"]))
        self.assertContains(response, 'href="tel:031213700"')
        self.assertContains(response, "مسیریابی")
        self.assertContains(response, "https://example.com/approved")
        self.assertNotContains(response, 'href="https://example.com/unapproved"')

    def test_postal_box_remains_visible_without_map_links(self):
        Ad.objects.filter(slug="directory-fix-clean").update(
            address="Box 92150, 120 08 Stockholm (آدرس پستی)",
        )
        response = self.client.get(reverse("ads:ad_detail", args=["directory-fix-clean"]))
        self.assertContains(response, "Box 92150, 120 08 Stockholm")
        self.assertNotContains(response, "آدرس پستی")
        self.assertNotContains(response, "www.google.com/maps/")
        self.assertContains(response, 'href="tel:031213700"')

    def test_mixed_address_only_sends_visiting_address_to_maps(self):
        Ad.objects.filter(slug="directory-fix-clean").update(
            address="Besöksadress: Testvägen 12\n411 20 Göteborg\nPostadress: Box 92150",
        )
        response = self.client.get(reverse("ads:ad_detail", args=["directory-fix-clean"]))
        self.assertContains(response, "destination=Testv%C3%A4gen%2012%2C%20411%2020%20G%C3%B6teborg")
        self.assertNotContains(response, "destination=Bes")
        self.assertNotContains(response, "Box%2092150")


    def test_existing_swedish_address_has_no_foreign_note_in_page_or_map(self):
        Ad.objects.filter(slug="directory-fix-clean").update(
            address="Hammarby Fabriksväg 25, plan 6, 120 30 Stockholm (دفتر مرکزی)",
        )
        response = self.client.get(reverse("ads:ad_detail", args=["directory-fix-clean"]))
        self.assertContains(response, "Hammarby Fabriksväg 25, plan 6, 120 30 Stockholm")
        self.assertContains(response, 'dir="auto">دفتر مرکزی</span>')
        self.assertNotContains(response, 'dir="ltr">Hammarby Fabriksväg 25, plan 6, 120 30 Stockholm (دفتر مرکزی)')
        self.assertContains(response, "destination=Hammarby%20Fabriksv%C3%A4g%2025%2C%20plan%206%2C%20120%2030%20Stockholm")

    def test_edit_form_rejects_annotations_and_accepts_swedish_address(self):
        from .forms import AdForm

        ad = Ad.objects.get(slug="directory-fix-clean")
        fields = {"title": ad.title, "category": ad.category_id, "city": ad.city, "target_url": ad.target_url}
        for invalid in ("Testvägen 12, Göteborg (دفتر مرکزی)", "Testvägen 12, Göteborg (huvudkontor)"):
            form = AdForm(data={**fields, "address": invalid}, instance=ad)
            self.assertIn("address", form.errors)
        form = AdForm(data={**fields, "address": "Testvägen 12, plan 6, 411 20 Göteborg"}, instance=ad)
        self.assertNotIn("address", form.errors)


    def test_legacy_note_about_separate_postal_address_keeps_directions(self):
        Ad.objects.filter(slug="directory-fix-clean").update(
            address="Hotellplatsen 2, Göta Källare, Göteborg — آدرس مراجعه؛ آدرس پستی مجموعه متفاوت است.",
        )
        response = self.client.get(reverse("ads:ad_detail", args=["directory-fix-clean"]))
        self.assertContains(response, "destination=Hotellplatsen%202%2C%20G%C3%B6ta%20K%C3%A4llare%2C%20G%C3%B6teborg")
        self.assertContains(response, "توضیح مراجعه")

    def test_legacy_directions_exclude_whole_note_and_its_phone_number(self):
        Ad.objects.filter(slug="directory-fix-clean").update(
            address="Mässans gata 24, 412 51 Göteborg — شماره عمومی 031-750 88 00.",
        )
        response = self.client.get(reverse("ads:ad_detail", args=["directory-fix-clean"]))
        self.assertContains(response, 'destination=M%C3%A4ssans%20gata%2024%2C%20412%2051%20G%C3%B6teborg"')
        self.assertContains(response, "031-750 88 00")

    def test_service_area_is_displayed_as_note_without_directions(self):
        Ad.objects.filter(slug="directory-fix-clean").update(address="Hela Sverige")
        response = self.client.get(reverse("ads:ad_detail", args=["directory-fix-clean"]))
        self.assertContains(response, "Hela Sverige")
        self.assertNotContains(response, "www.google.com/maps/")

    def test_explicit_postal_address_never_becomes_map_destination(self):
        Ad.objects.filter(slug="directory-fix-clean").update(
            address="", postal_address="Box 92150, 120 08 Stockholm", address_note="مراجعه با هماهنگی",
        )
        response = self.client.get(reverse("ads:ad_detail", args=["directory-fix-clean"]))
        self.assertContains(response, "Box 92150, 120 08 Stockholm")
        self.assertContains(response, "مراجعه با هماهنگی")
        self.assertNotContains(response, "www.google.com/maps/")


    def test_swedish_sankt_abbreviation_is_kept_in_destination(self):
        Ad.objects.filter(slug="directory-fix-clean").update(
            address="S:t Eriksgatan 46, ingång C, Stockholm (بازدید با هماهنگی قبلی)",
        )
        response = self.client.get(reverse("ads:ad_detail", args=["directory-fix-clean"]))
        self.assertContains(response, "destination=S%3At%20Eriksgatan%2046")
