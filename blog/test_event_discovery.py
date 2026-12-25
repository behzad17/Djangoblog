from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .forms import PostForm
from .models import Category, Post

NOW = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)

class EventDiscoveryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(slug="events-announcements", name="رویدادها")
        cls.author = get_user_model().objects.create_user(username="discovery")
        cls.event = Post.objects.create(category=cls.category, author=cls.author,
            title="اسکیت خانوادگی", status=1, content="فعالیت زمستانی",
            event_start_date=date(2026,12,26), event_end_date=date(2027,1,9),
            event_city="Borås", event_location="Iskristallen Arena, Armbågavägen 6",
            event_type="family", event_cost="free", event_language="multi-fa",
            event_sessions=[{"start":"2026-12-26 12:00", "end":"2026-12-26 13:00"},
                            {"start":"2027-01-09 12:00", "end":"2027-01-09 13:00"}])
        cls.legacy = Post.objects.create(category=cls.category, author=cls.author,
            title="نمایشگاه قدیمی", status=1, content="نمایشگاه",
            event_start_date=date(2026,12,25), event_end_date=date(2026,12,31),
            event_location="Scandinavium, Göteborg")
        cls.list_url = reverse("category_posts", args=[cls.category.slug])

    def setUp(self):
        mocked = patch("blog.event_schedule.timezone.now", return_value=NOW)
        mocked.start()
        self.addCleanup(mocked.stop)

    def form_data(self, **kwargs):
        return {"category": self.category.pk, "title":"برنامه جدید", "content":"متن",
                "event_start_date":"2026-12-26","event_end_date":"2027-01-09",
                "event_city":"Borås", "event_type":"family","event_cost":"free","event_language":"fa",
                "event_sessions":"2026-12-26 12:00 | 2026-12-26 13:00\n2027-01-09 12:00 | 2027-01-09 13:00", **kwargs}

    def test_form_round_trip(self):
        form = PostForm(self.form_data())
        self.assertTrue(form.is_valid(), form.errors)
        post = form.save(commit=False)
        self.assertEqual(len(post.event_sessions), 2)
        post.author = self.author
        post.save()
        self.assertIn("2027-01-09 12:00", PostForm(instance=post).initial["event_sessions"])

    def test_form_rejects_bad_sessions(self):
        for value in ("2026-12-26 14:00 | 2026-12-26 12:00", "wrong", "2026-12-20 12:00 | 2026-12-20 13:00"):
            form = PostForm(self.form_data(event_sessions=value))
            self.assertFalse(form.is_valid())
            self.assertIn("event_sessions", form.errors)

    def test_filters_combine(self):
        response = self.client.get(self.list_url, {"when":"weekend","type":"family","cost":"free","language":"fa","city":"Borås"})
        self.assertEqual(list(response.context["post_list"]), [self.event])
        self.assertContains(response, "رایگان")
        self.assertContains(response, "2026-12-26 12:00")
        self.assertEqual(list(self.client.get(self.list_url, {"when":"today","cost":"free"}).context["post_list"]), [])

    def test_legacy_location_and_unknown_cost(self):
        response = self.client.get(self.list_url, {"city":"Göteborg"})
        self.assertEqual(list(response.context["post_list"]), [self.legacy])
        self.assertNotContains(response, 'value="scandinavium"')
        self.assertEqual(list(self.client.get(self.list_url, {"cost":"free"}).context["post_list"]), [self.event])

    def test_calendar_only_exact_days(self):
        response = self.client.get(self.list_url, {"view":"calendar","month":"2027-01","type":"family"})
        self.assertEqual(response.status_code, 200)
        days = {day["date"].day for week in response.context["calendar_weeks"] for day in week
                if day["in_month"] and self.event in day["events"]}
        self.assertEqual(days, {9})
        self.assertContains(response, "ماه قبل")
        self.assertContains(response, "ماه بعد")

    def test_detail_and_ics(self):
        self.event.external_url = "https://example.com/tickets"
        self.event.save()
        response = self.client.get(self.event.get_absolute_url())
        self.assertContains(response, "افزودن به تقویم شخصی")
        self.assertContains(response, "مسیریابی")
        self.assertNotContains(response, self.event.external_url)
        download = self.client.get(reverse("event_calendar", args=[self.event.pk]))
        self.assertEqual(download.status_code, 200)
        self.assertIn("text/calendar", download["Content-Type"])
        text = download.content.decode()
        self.assertEqual(text.count("BEGIN:VEVENT"), 2)
        self.assertIn("DTSTART:20261226T110000Z", text)
        self.assertIn("DTSTART:20270109T110000Z", text)
        self.event.status = 0
        self.event.save()
        self.assertEqual(self.client.get(reverse("event_calendar", args=[self.event.pk])).status_code, 404)

    def test_legacy_ics_exclusive_end(self):
        download = self.client.get(reverse("event_calendar",args=[self.legacy.pk]))
        self.assertContains(download, "DTSTART;VALUE=DATE:20261225")
        self.assertContains(download, "DTEND;VALUE=DATE:20270101")

    @override_settings(RATELIMIT_ENABLE=False)
    def test_create_route_saves_sessions_and_metadata(self):
        profile = self.author.profile
        profile.is_site_verified = True
        profile.can_publish_without_approval = True
        profile.save()
        self.client.force_login(self.author)
        response = self.client.get(reverse("create_post"))
        self.assertContains(response, 'id="id_event_sessions"')
        self.assertContains(response, "افزودن نوبت")
        response = self.client.post(reverse("create_post"), self.form_data())
        self.assertEqual(response.status_code, 302)
        post = Post.objects.get(title="برنامه جدید")
        self.assertEqual(post.event_cost, "free")
        self.assertEqual(post.status, 1)
        self.assertEqual(len(post.event_sessions), 2)
        self.assertContains(self.client.get(post.get_absolute_url()), "2027-01-09 12:00")
        selected = self.client.get(reverse("event_calendar", args=[post.pk]), {"session": 1})
        self.assertEqual(selected.content.decode().count("BEGIN:VEVENT"), 1)
        self.assertIn("DTSTART:20270109T110000Z", selected.content.decode())

    def test_cost_is_only_in_details_not_event_cards(self):
        self.event.event_cost = "paid"
        self.event.event_price = "۱۹۵ تا ۷۱۰ کرون"
        self.event.save()
        # Cost filtering remains available, but the cards contain no cost badge.
        response = self.client.get(self.list_url, {"cost": "paid"})
        self.assertEqual(list(response.context["post_list"]), [self.event])
        html = response.content.decode()
        cards = html.split('<div class="event-card-row mb-4">', 1)[1]
        self.assertNotIn("۱۹۵ تا ۷۱۰ کرون", cards)
        self.assertNotIn(">پولی</span>", cards)
        self.assertNotIn(">رایگان</span>", cards)
        self.assertContains(response, "کودک و خانواده")
        self.assertContains(self.client.get(self.event.get_absolute_url()), "۱۹۵ تا ۷۱۰ کرون")

    def test_discovery_toolbar_preserves_navigation_filters_and_calendar(self):
        response = self.client.get(self.list_url, {"city": "borås", "when": "weekend", "cost": "free"})
        self.assertEqual(list(response.context["post_list"]), [self.event])
        self.assertContains(response, 'class="event-discovery-panel"')
        self.assertContains(response, 'class="event-view-switch"')
        self.assertContains(response, 'href="/my-events/"')
        self.assertContains(response, 'id="event-cost"')
        self.assertContains(response, '<option value="free" selected>')
        self.assertContains(response, 'event-discovery.css')
        self.assertContains(response, 'پاک کردن فیلترها')
        calendar_response = self.client.get(self.list_url, {"view": "calendar", "month": "2027-01", "city": "borås"})
        self.assertContains(calendar_response, 'class="event-filter-grid is-calendar"')
        self.assertContains(calendar_response, 'name="month" value="2027-01"')
        self.assertNotContains(calendar_response, 'id="event-when"')
        self.assertContains(calendar_response, 'class="event-view-tab is-active"')
