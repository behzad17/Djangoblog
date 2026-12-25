from django.test import TestCase
from django.urls import reverse


class SiteSearchPanelTests(TestCase):
    def setUp(self):
        self.url = reverse("site_search")

    def test_empty_search_uses_shared_panel_without_clear_action(self):
        response = self.client.get(self.url)
        self.assertContains(response, "css/components/directory-search-panel.css")
        self.assertContains(response, 'aria-labelledby="site-search-heading"')
        self.assertContains(response, 'id="site-query"')
        self.assertContains(response, 'value="" maxlength="200"')
        self.assertNotContains(response, 'id="site-search-clear"')
        self.assertNotContains(response, 'aria-label="بخش‌های نتایج جست‌وجو"')

    def test_result_clear_link_returns_to_original_search(self):
        response = self.client.get(self.url, {"q": "ba"})
        self.assertContains(response, f'href="{self.url}" id="site-search-clear"')
        self.assertContains(response, "پاک کردن جست‌وجو")
        self.assertContains(response, 'value="ba"')
        self.assertContains(response, 'aria-label="بخش‌های نتایج جست‌وجو"')

    def test_clear_link_discards_section_archive_and_page(self):
        response = self.client.get(self.url, {
            "q": "test-not-found", "section": "events", "archive": "1", "page": "2",
        })
        self.assertContains(response, f'href="{self.url}" id="site-search-clear"')
        self.assertContains(response, 'name="section" value="events"')
        self.assertContains(response, 'name="archive" value="1"')
        self.assertContains(response, "نتیجه‌ای در این بخش پیدا نشد.")
        reset_response = self.client.get(self.url)
        self.assertNotContains(reset_response, 'name="section"')
        self.assertNotContains(reset_response, 'name="archive"')
        self.assertNotContains(reset_response, 'id="site-search-clear"')
