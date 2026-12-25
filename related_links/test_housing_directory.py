from importlib import import_module
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

from django.apps import apps
from django.db import connection
from django.test import TestCase
from django.urls import reverse

from related_links.models import RelatedLink, UsefulLinkCategory, UsefulLinkResourceType


migration = import_module("related_links.migrations.0010_replace_public_figures_with_housing")


class HousingDirectoryTests(TestCase):
    def setUp(self):
        self.housing = UsefulLinkCategory.objects.get(slug="housing")
        self.previous = UsefulLinkCategory.objects.get(slug="public-figures")
        self.url = reverse("related_links:links_list")

    def test_seeded_category_replaces_public_figures(self):
        self.assertTrue(self.housing.is_active)
        self.assertFalse(self.previous.is_active)
        self.assertEqual(self.housing.name_fa, "مسکن و اجاره‌خانه")
        links = self.housing.links.filter(is_active=True)
        self.assertEqual(links.count(), len(migration.HOUSING_LINKS))
        self.assertEqual(links.values("url").distinct().count(), links.count())
        self.assertTrue(all(link.short_description for link in links))

    def test_directory_and_homepage_display_housing_instead_of_public_figures(self):
        response = self.client.get(self.url)
        active_slugs = {category.slug for category in response.context["categories"]}
        self.assertIn("housing", active_slugs)
        self.assertNotIn("public-figures", active_slugs)
        self.assertContains(response, "مسکن و اجاره‌خانه")
        self.assertContains(response, "?category=housing")
        self.assertNotContains(response, "?category=public-figures")

        homepage = self.client.get(reverse("home"))
        self.assertEqual(homepage.status_code, 200)
        homepage_slugs = {
            category.slug for category in homepage.context["homepage_useful_link_categories"]
        }
        self.assertIn("housing", homepage_slugs)
        self.assertNotIn("public-figures", homepage_slugs)

    def test_housing_listing_has_seeded_links_and_can_be_searched(self):
        response = self.client.get(self.url, {"category": "housing"})
        self.assertContains(response, "Boplats Väst")
        self.assertContains(response, "HomeQ")
        self.assertContains(response, "Hemnet")

        search = self.client.get(self.url, {"q": "HomeQ"})
        self.assertContains(search, "HomeQ")
        self.assertIn("housing", {link.category.slug for link in search.context["links"]})

    def test_compact_search_panel_preserves_fields_selection_and_reset(self):
        landing = self.client.get(self.url)
        self.assertContains(landing, "css/components/directory-search-panel.css")
        self.assertContains(landing, 'aria-labelledby="useful-link-search-heading"')
        self.assertContains(landing, f'action="{self.url}"')
        response = self.client.get(self.url, {"category": "housing", "q": "HomeQ"})
        self.assertContains(response, "css/components/directory-search-panel.css")
        self.assertContains(response, 'id="useful-link-q" type="search" name="q" value="HomeQ"')
        self.assertContains(response, 'id="useful-link-category" name="category"')
        self.assertContains(response, '<option value="housing" selected>')
        self.assertContains(response, f'href="{self.url}?category=housing"')
        self.assertContains(response, "پاک کردن جست‌وجو")
        self.assertTrue(any("HomeQ" in link.title for link in response.context["links"]))

    def test_retired_category_redirects_to_housing(self):
        response = self.client.get(self.url, {"category": "public-figures"})
        self.assertRedirects(response, self.url + "?category=housing")

    def test_retired_category_preserves_search_and_type_filters(self):
        response = self.client.get(
            self.url, {"category": "public-figures", "q": "HomeQ", "type": "online-service"}
        )
        self.assertEqual(response.status_code, 302)
        query = parse_qs(urlsplit(response.url).query)
        self.assertEqual(query, {
            "category": ["housing"], "q": ["HomeQ"], "type": ["online-service"]
        })

    def test_retired_category_falls_back_to_directory_if_housing_disabled(self):
        self.housing.is_active = False
        self.housing.save(update_fields=["is_active"])
        response = self.client.get(self.url, {"category": "public-figures"})
        self.assertRedirects(response, self.url)

    def test_seed_is_idempotent_and_preserves_legacy_links(self):
        old_link = RelatedLink.objects.create(
            category=self.previous,
            resource_type=UsefulLinkResourceType.objects.get(slug="website"),
            slug="legacy-public-figure-test",
            title="Legacy resource",
            url="https://example.com/legacy",
        )
        count = self.housing.links.count()
        migration.seed_housing_category(apps, SimpleNamespace(connection=connection))
        old_link.refresh_from_db()
        self.assertEqual(old_link.category_id, self.previous.pk)
        self.assertEqual(self.housing.links.count(), count)
