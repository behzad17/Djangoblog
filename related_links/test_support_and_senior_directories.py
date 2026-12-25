from importlib import import_module
from types import SimpleNamespace

from django.apps import apps
from django.db import connection
from django.test import TestCase
from django.urls import reverse

from related_links.models import RelatedLink, UsefulLinkCategory, UsefulLinkResourceType

categories_migration = import_module('related_links.migrations.0013_add_support_and_senior_categories')
links_migration = import_module('related_links.migrations.0014_seed_support_and_senior_links')


class SupportAndSeniorDirectoryTests(TestCase):
    def setUp(self):
        self.directory_url = reverse('related_links:links_list')
        self.slugs = [row[0] for row in categories_migration.CATEGORIES]
        self.schema_editor = SimpleNamespace(connection=connection)

    def test_seeded_categories_have_exact_labels_and_order(self):
        categories = list(UsefulLinkCategory.objects.filter(slug__in=self.slugs))
        self.assertEqual([row.slug for row in categories], self.slugs)
        for category, (_, name_en, name_fa, icon, description) in zip(categories, categories_migration.CATEGORIES):
            with self.subTest(category=category.slug):
                self.assertEqual(category.name_en, name_en)
                self.assertEqual(category.name_fa, name_fa)
                self.assertEqual(category.icon, icon)
                self.assertEqual(category.description, description)
                self.assertTrue(category.is_active)
        self.assertTrue(UsefulLinkCategory.objects.get(slug='housing').is_active)
        self.assertFalse(UsefulLinkCategory.objects.get(slug='public-figures').is_active)
        previous_slugs = ['work-rights', 'transport-driving', 'consumer-legal', 'business-startup', 'culture-leisure']
        previous = list(UsefulLinkCategory.objects.filter(slug__in=previous_slugs, is_active=True))
        self.assertEqual([row.slug for row in previous], previous_slugs)
        self.assertLess(max(row.display_order for row in previous), categories[0].display_order)

    def test_directory_and_homepage_context_include_every_new_category(self):
        directory = self.client.get(self.directory_url)
        homepage = self.client.get(reverse('home'))
        self.assertEqual(directory.status_code, 200)
        self.assertEqual(homepage.status_code, 200)
        home_slugs = [category.slug for category in homepage.context['homepage_useful_link_categories']]
        self.assertEqual([slug for slug in home_slugs if slug in self.slugs], self.slugs)
        for slug, _, name, _, _ in categories_migration.CATEGORIES:
            with self.subTest(category=slug):
                self.assertContains(directory, name)
                self.assertContains(directory, f'?category={slug}')
        self.assertContains(homepage, self.directory_url)

    def test_each_category_contains_resources_and_is_searchable(self):
        for slug, rows in links_migration.LINKS.items():
            with self.subTest(category=slug):
                links = RelatedLink.objects.filter(category__slug=slug, is_active=True)
                self.assertEqual(links.count(), len(rows))
                self.assertGreaterEqual(links.count(), 20)
                response = self.client.get(self.directory_url, {'category': slug})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context['active_category'].slug, slug)
                self.assertEqual(len(response.context['links']), len(rows))
                title, url, resource_type, summary, source = rows[0]
                self.assertContains(response, url)
                self.assertContains(response, summary)
                link = links.get(url=url)
                self.assertEqual(link.title, title)
                self.assertEqual(link.resource_type.slug, resource_type)
                self.assertEqual(link.source_name, source)
                search = self.client.get(self.directory_url, {'q': title.split(' – ')[0].split(' | ')[0]})
                self.assertIn(link, search.context['links'])
                filtered = self.client.get(self.directory_url, {'category': slug, 'type': resource_type})
                self.assertIn(link, filtered.context['links'])
                self.assertTrue(all(row.resource_type.slug == resource_type for row in filtered.context['links']))

    def test_urls_have_valid_metadata_and_no_canonical_duplicates(self):
        urls = set()
        for link in RelatedLink.objects.filter(category__slug__in=self.slugs):
            with self.subTest(link=link.slug):
                link.full_clean()
                key = links_migration.canonical_url(link.url)
                self.assertNotIn(key, urls)
                self.assertTrue(link.short_description)
                self.assertTrue(link.source_name)
                self.assertTrue(link.url.startswith('https://'))
                urls.add(key)
        old_urls = {links_migration.canonical_url(url) for url in RelatedLink.objects.exclude(category__slug__in=self.slugs).values_list('url', flat=True)}
        self.assertFalse(urls.intersection(old_urls))

    def test_seeds_are_idempotent_and_preserve_existing_editorial_fields(self):
        category = UsefulLinkCategory.objects.get(slug='volunteer-associations')
        category.description = 'Custom description'
        category.save(update_fields=['description'])
        link = category.links.first()
        link.short_description = 'Custom link description'
        link.save(update_fields=['short_description'])
        old_categories, old_links = UsefulLinkCategory.objects.count(), RelatedLink.objects.count()
        categories_migration.add_categories(apps, self.schema_editor)
        links_migration.seed_links(apps, self.schema_editor)
        category.refresh_from_db()
        link.refresh_from_db()
        self.assertEqual(category.description, 'Custom description')
        self.assertEqual(link.short_description, 'Custom link description')
        self.assertEqual(UsefulLinkCategory.objects.count(), old_categories)
        self.assertEqual(RelatedLink.objects.count(), old_links)

    def test_duplicate_in_existing_category_is_not_moved_or_recreated(self):
        link = RelatedLink.objects.get(category__slug='volunteer-associations', url='https://www.volontarbyran.org/uppdrag/sok')
        link.delete()
        previous_category = UsefulLinkCategory.objects.get(slug='government')
        legacy = RelatedLink.objects.create(
            category=previous_category,
            resource_type=UsefulLinkResourceType.objects.get(slug='website'),
            slug='legacy-volunteer-link', title='Original editorial title',
            url='http://volontarbyran.org/uppdrag/SOK/?utm_source=legacy',
            short_description='Original description', is_active=True,
        )
        old_count = RelatedLink.objects.count()
        links_migration.seed_links(apps, self.schema_editor)
        legacy.refresh_from_db()
        self.assertEqual(legacy.category_id, previous_category.pk)
        self.assertEqual(legacy.title, 'Original editorial title')
        self.assertEqual(legacy.short_description, 'Original description')
        self.assertEqual(RelatedLink.objects.count(), old_count)
        self.assertFalse(RelatedLink.objects.filter(category__slug='volunteer-associations', url='https://www.volontarbyran.org/uppdrag/sok').exists())

    def test_rollback_is_nondestructive_and_seed_order_is_explicit(self):
        self.assertIn(('related_links', '0013_add_support_and_senior_categories'), links_migration.Migration.dependencies)
        old_categories, old_links = UsefulLinkCategory.objects.count(), RelatedLink.objects.count()
        links_migration.Migration.operations[0].reverse_code(apps, self.schema_editor)
        categories_migration.Migration.operations[0].reverse_code(apps, self.schema_editor)
        self.assertEqual(UsefulLinkCategory.objects.count(), old_categories)
        self.assertEqual(RelatedLink.objects.count(), old_links)

    def test_url_normalization_preserves_meaningful_queries(self):
        self.assertEqual(links_migration.canonical_url('http://www.example.se/Info/?utm_source=foo&b=2&a=1#item'), links_migration.canonical_url('https://example.se/info?a=1&b=2'))
        self.assertNotEqual(links_migration.canonical_url('https://example.se/info?town=1'), links_migration.canonical_url('https://example.se/info?town=2'))
