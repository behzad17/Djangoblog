from datetime import timedelta

from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from ads.models import Ad, AdCategory
from blog.models import Category, Post, UserProfile


@override_settings(ADMIN_NOTIFICATION_ENABLED=False, EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class HomepageQueryBudgetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user(username='homepage-probe-user')
        UserProfile.objects.filter(user=cls.author).update(can_publish_without_approval=True)
        news = Category.objects.create(slug='homepage-probe-news', name='Probe news')
        events = Category.objects.create(slug='events-announcements', name='Probe events')
        today = timezone.localdate()
        Post.objects.bulk_create([
            Post(title=f'Probe article {i}', slug=f'probe-article-{i}', author=cls.author,
                 category=news, content='Probe article content', status=1)
            for i in range(30)
        ])
        cls.event = Post.objects.create(title='Upcoming Prague event', slug='probe-event', author=cls.author,
                                        category=events, content='Event info', status=1,
                                        event_start_date=today + timedelta(days=1), event_city='Göteborg')
        category = AdCategory.objects.create(name='Probe ads', slug='homepage-query-probe-ads')
        Ad.objects.bulk_create([
            Ad(title=f'Probe Pro company {i}', slug=f'homepage-query-ad-{i}', category=category,
               owner=cls.author, image='sample/probe', target_url='https://example.invalid/',
               plan='pro', is_approved=True, is_active=True, url_approved=True)
            for i in range(14)
        ])

    def test_homepage_uses_only_visible_sections_with_nine_queries(self):
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(captured), 9, '\n'.join(q['sql'] for q in captured))
        self.assertNotIn('homepage_business_categories', response.context)
        self.assertNotIn('homepage_useful_link_categories', response.context)
        self.assertNotIn('popular_posts', response.context)
        self.assertNotIn('page_obj', response.context)
        self.assertContains(response, 'Probe article 29')
        self.assertContains(response, 'Upcoming Prague event')
        self.assertContains(response, 'class="homepage-pro-card-item" role="listitem"', count=24)
        self.assertContains(response, 'تعرفه و سفارش تبلیغات در پیوند')
        self.assertEqual(response.context['community_stats']['published_posts'], 31)
        self.assertEqual(response.context['community_stats']['visible_businesses'], 14)

    def test_authenticated_homepage_keeps_user_and_live_counts(self):
        self.client.force_login(self.author)
        response = self.client.get(reverse('home'))
        self.assertContains(response, self.author.username)
        self.assertContains(response, 'Upcoming Prague event')
        self.assertEqual(response.context['community_stats']['published_posts'], 31)
        self.event.is_deleted = True
        self.event.save(update_fields=['is_deleted'])
        updated = self.client.get(reverse('home'))
        self.assertNotContains(updated, 'Upcoming Prague event')
        self.assertEqual(updated.context['community_stats']['published_posts'], 30)
