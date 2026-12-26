from django.test import TestCase
from django.urls import reverse

from ads.models import AdCategory


class HomepageBusinessCategoriesTests(TestCase):
    def test_directory_is_available_without_loading_homepage_grid(self):
        category = AdCategory.objects.create(
            name='خدمت تازه', slug='new-homepage-service', display_order=100,
        )
        homepage = self.client.get(reverse('home'))
        self.assertEqual(homepage.status_code, 200)
        self.assertNotContains(homepage, 'homepage-business-categories__card')
        self.assertNotIn('homepage_business_categories', homepage.context)
        self.assertContains(homepage, reverse('ads:ads_home'))
        directory = self.client.get(reverse('ads:ads_home'))
        self.assertEqual(list(directory.context['categories']), list(AdCategory.objects.order_by('display_order', 'name')))
        self.assertContains(directory, reverse('ads:ads_by_category', args=[category.slug]))

    def test_empty_directory_omits_section(self):
        AdCategory.objects.all().delete()
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'homepage-business-categories__card')
        self.assertNotContains(response, 'id="homepage-business-categories-mobile-heading"')
