from django.test import TestCase
from django.urls import reverse

from related_links.models import UsefulLinkCategory


class HomepageUsefulLinksTests(TestCase):
    def setUp(self):
        UsefulLinkCategory.objects.all().update(is_active=False)
        self.categories = [
            UsefulLinkCategory.objects.create(
                name_en=f"Topic {index}", name_fa=f"موضوع {index}",
                slug=f"homepage-topic-{index}", icon="bi-bank",
                display_order=17 - index,
            )
            for index in range(18)
        ]

    def test_all_active_categories_remain_available_in_directory(self):
        response = self.client.get(reverse("related_links:links_list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {category.pk for category in response.context["categories"]},
            {category.pk for category in self.categories},
        )
        for category in self.categories:
            self.assertContains(response, f'?category={category.slug}')

    def test_homepage_links_to_directory_without_loading_removed_grid(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, reverse("related_links:links_list"))
        self.assertNotContains(response, 'class="homepage-useful-links__card"')
        self.assertNotIn('homepage_useful_link_categories', response.context)
        self.assertContains(response, 'id="category-latest-posts-heading"')
        self.assertContains(response, 'class="mobile-homepage-banners')

    def test_inactive_categories_do_not_appear(self):
        self.categories[0].is_active = False
        self.categories[0].save()
        response = self.client.get(reverse("related_links:links_list"))
        self.assertNotContains(response, f'?category={self.categories[0].slug}')
        self.assertEqual(len(response.context["categories"]), 17)
