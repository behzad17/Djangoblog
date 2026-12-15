from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .forms import PostForm
from .models import Category, Post


class EventLocationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(slug='events-announcements', name='رویدادها')
        cls.author = get_user_model().objects.create_user(username='event-location-author')
        today = timezone.localdate()
        common = {
            'category': cls.category,
            'author': cls.author,
            'event_start_date': today,
            'event_end_date': today,
            'status': 1,
        }
        cls.event = Post.objects.create(
            **common, title='Konsert', slug='konsert',
            event_city='Göteborg', event_location='Götaplatsen 4',
        )
        cls.legacy_event = Post.objects.create(
            **common, title='Konsert Stockholm', slug='konsert-stockholm',
            event_location='Stockholm — Sveavägen 4',
        )

    def form_data(self, **location):
        return {
            'category': self.category.pk,
            'title': 'Event',
            'content': 'Event details',
            'event_start_date': self.event.event_start_date.isoformat(),
            'event_end_date': self.event.event_end_date.isoformat(),
            **location,
        }

    def test_form_saves_city_and_address_separately(self):
        form = PostForm(self.form_data(event_city='Göteborg', event_location='Götaplatsen 4'))
        self.assertTrue(form.is_valid(), form.errors)
        post = form.save(commit=False)
        self.assertEqual(post.event_city, 'Göteborg')
        self.assertEqual(post.event_location, 'Götaplatsen 4')
        self.assertIn('data-event-category="true"', str(form['category']))

    def test_edit_preserves_location_for_legacy_events(self):
        form = PostForm(self.form_data(event_location=self.legacy_event.event_location), instance=self.legacy_event)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().event_location, 'Stockholm — Sveavägen 4')

    def test_city_address_and_keyword_filters_work_together(self):
        url = reverse('category_posts', args=[self.category.slug])
        response = self.client.get(url, {'city': 'گوتنبرگ', 'address': 'götaplatsen 4', 'q': 'konsert'})
        self.assertEqual(list(response.context['post_list']), [self.event])
        self.assertNotContains(response, 'name="address"')
        self.assertNotContains(response, 'name="q"')
        self.assertContains(response, f'href="{reverse("create_post")}"')

    def test_address_filter_also_finds_legacy_locations(self):
        url = reverse('category_posts', args=[self.category.slug])
        response = self.client.get(url, {'address': 'Sveavägen'})
        self.assertEqual(list(response.context['post_list']), [self.legacy_event])

    def test_city_choices_are_sorted_and_match_persian_events(self):
        for index, city in enumerate(('اوربرو', 'بوروس', 'یوتبوری', 'شهر نمونه')):
            Post.objects.create(
                category=self.category, author=self.author, title=city,
                slug=f'city-{index}', event_start_date=self.event.event_start_date,
                event_city=city, status=1,
            )

        url = reverse('category_posts', args=[self.category.slug])
        response = self.client.get(url, {'city': 'Göteborg'})
        self.assertEqual(
            [label for _, label in response.context['event_cities']],
            ['Borås', 'Göteborg', 'Stockholm', 'Örebro', 'شهر نمونه'],
        )
        self.assertEqual(
            set(response.context['post_list'].object_list.values_list('event_city', flat=True)),
            {'Göteborg', 'یوتبوری'},
        )
        self.assertContains(response, '<option value="göteborg" selected>Göteborg</option>')
