from datetime import date, datetime, timezone
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from .models import Category, EventPreference, Favorite, Post
from notifications.constants import NotificationType
from notifications.event_notifications import send_event_notifications
from notifications.models import Notification

class MyEventsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_user(username="one")
        cls.other = User.objects.create_user(username="two")
        cls.cat = Category.objects.create(slug="events-announcements", name="رویدادها")
        cls.other_cat = Category.objects.create(slug="news", name="اخبار")
        common = dict(category=cls.cat, author=cls.user, content="متن", status=1)
        cls.match = Post.objects.create(**common, title="اسکیت خانواده", event_city="Borås",
             event_type="family", event_cost="free", event_start_date=date(2027,1,8),
             event_end_date=date(2027,1,9), event_sessions=[
                 {"start":"2027-01-08 12:00","end":"2027-01-08 13:00"},
                 {"start":"2027-01-09 12:00","end":"2027-01-09 13:00"},
             ])
        cls.unmatched = Post.objects.create(**common, title="کنسرت تهران", event_city="Göteborg", event_type="music",
             event_start_date=date(2027,1,9), event_end_date=date(2027,1,9))
        cls.gap = Post.objects.create(**common, title="نوبت دورتر", event_city="Borås", event_type="family",
             event_start_date=date(2027,1,8), event_end_date=date(2027,1,12), event_sessions=[
                 {"start":"2027-01-08 12:00","end":"2027-01-08 13:00"},
                 {"start":"2027-01-12 12:00","end":"2027-01-12 13:00"}])
        cls.draft = Post.objects.create(category=cls.cat,author=cls.user,title="پیش‌نویس",content="متن",status=0,
             event_city="Borås",event_type="family",event_start_date=date(2027,1,9),event_end_date=date(2027,1,9))
        cls.deleted = Post.objects.create(**common, title="حذف شده", is_deleted=True, event_city="Borås", event_type="family",
             event_start_date=date(2027,1,9), event_end_date=date(2027,1,9))
        cls.past = Post.objects.create(**common,title="گذشته",event_city="Borås",event_type="family",
             event_start_date=date(2027,1,1),event_end_date=date(2027,1,1))
        cls.news = Post.objects.create(category=cls.other_cat, author=cls.user, title="خبر عادی",content="متن",status=1)
        cls.url = reverse("my_events")

    def setUp(self):
        mocked = patch("blog.event_schedule.timezone.now", return_value=datetime(2027,1,7,8,tzinfo=timezone.utc))
        mocked.start()
        self.addCleanup(mocked.stop)

    def test_guest_login_and_private_opt_in_defaults(self):
        self.assertEqual(self.client.get(self.url).status_code,302)
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertContains(response,"رویدادهای من")
        self.assertContains(response,"شهرهای موردعلاقه")
        self.assertFalse(EventPreference.objects.filter(user=self.user).exists())
        self.assertFalse(response.context['form']['reminders_enabled'].value())

    def test_preferences_and_dashboard_filter_actual_sessions(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {"cities":["borås"], "types":["family"], "weekend_digest_enabled":"on",
                                               "user":self.other.pk})
        self.assertRedirects(response,self.url)
        pref = EventPreference.objects.get(user=self.user)
        self.assertEqual(pref.cities,["borås"])
        self.assertTrue(pref.weekend_digest_enabled)
        self.assertFalse(pref.reminders_enabled)
        self.assertFalse(EventPreference.objects.filter(user=self.other).exists())
        response = self.client.get(self.url)
        self.assertEqual(response.context["weekend_events"],[self.match])
        self.assertNotContains(response,"پیش‌نویس")
        self.assertNotContains(response,"حذف شده")
        self.client.post(self.url,{"cities":["borås"],"types":["family"]})
        pref.refresh_from_db()
        self.assertFalse(pref.weekend_digest_enabled)

    def test_save_uses_existing_favorites_and_is_private(self):
        self.client.force_login(self.user)
        url=reverse("set_event_saved",args=[self.match.pk])
        self.assertEqual(self.client.get(url).status_code,405)
        self.assertEqual(self.client.post(url,{"action":"save"}).status_code,302)
        self.client.post(url,{"action":"save"})
        self.assertEqual(Favorite.objects.filter(user=self.user,post=self.match).count(),1)
        Favorite.objects.create(user=self.user,post=self.past)
        Favorite.objects.create(user=self.user,post=self.news)
        Favorite.objects.create(user=self.other,post=self.unmatched)
        response=self.client.get(self.url)
        self.assertEqual(response.context["saved_upcoming"],[self.match])
        self.assertEqual(response.context["saved_archived"],[self.past])
        self.client.post(url,{"action":"remove"})
        self.assertFalse(Favorite.objects.filter(user=self.user,post=self.match).exists())
        self.assertTrue(Favorite.objects.filter(user=self.other,post=self.unmatched).exists())
        self.assertEqual(self.client.post(reverse("set_event_saved",args=[self.draft.pk]),{"action":"save"}).status_code,404)

    def test_notifications_explicit_opt_in_dry_run_and_dedup(self):
        pref=EventPreference.objects.create(user=self.user,cities=["borås"],types=["family"],
                                           reminders_enabled=True,weekend_digest_enabled=True)
        EventPreference.objects.create(user=self.other)  # opt-out by default
        Favorite.objects.create(user=self.user,post=self.match)
        Favorite.objects.create(user=self.other,post=self.match)
        Favorite.objects.create(user=self.user,post=self.draft)
        before=Notification.objects.count()
        dry=send_event_notifications(dry_run=True)
        self.assertEqual(dry["reminders"],1)
        self.assertEqual(dry["weekend"],1)
        self.assertEqual(Notification.objects.count(),before)
        real=send_event_notifications()
        self.assertEqual(real["reminders"],1)
        self.assertEqual(real["weekend"],1)
        qs=Notification.objects.filter(recipient=self.user,notification_type__in=[NotificationType.EVENT_REMINDER,NotificationType.EVENT_WEEKEND])
        self.assertEqual(qs.count(),2)
        digest=qs.get(notification_type=NotificationType.EVENT_WEEKEND)
        self.assertIn(self.match.title,digest.message)
        self.assertNotIn(self.gap.title,digest.message)
        self.assertNotIn(self.unmatched.title,digest.message)
        reminder=qs.get(notification_type=NotificationType.EVENT_REMINDER)
        self.assertIn("12:00",reminder.message)
        self.assertFalse(reminder.email_sent)
        second=send_event_notifications()
        self.assertEqual(second["duplicates"],2)
        self.assertEqual(qs.count(),2)
        self.assertFalse(Notification.objects.filter(recipient=self.other,notification_type__in=[NotificationType.EVENT_REMINDER,NotificationType.EVENT_WEEKEND]).exists())
        pref.reminders_enabled=False
        pref.weekend_digest_enabled=False
        pref.save()
        self.assertEqual(send_event_notifications(today=date(2027,1,8))["eligible_users"],0)

    def test_email_only_when_opted_in_and_verified(self):
        from allauth.account.models import EmailAddress
        from django.core import mail
        from django.test import override_settings
        for user in [self.user,self.other]:
            user.email = f"{user.username}@example.test"
            user.save(update_fields=["email"])
            EventPreference.objects.create(user=user,reminders_enabled=True,emails_enabled=True)
            Favorite.objects.create(user=user,post=self.match)
        EmailAddress.objects.create(user=self.user,email=self.user.email,verified=True,primary=True)
        EmailAddress.objects.create(user=self.other,email=self.other.email,verified=False,primary=True)
        with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
            self.assertEqual(send_event_notifications(dry_run=True)["reminders"],2)
            with self.captureOnCommitCallbacks(execute=True):
                result=send_event_notifications()
            self.assertEqual(result["reminders"],2)
            self.assertEqual(len(mail.outbox),1)
            self.assertEqual(mail.outbox[0].to,[self.user.email])
            self.assertIn("مدیریت یا خاموش کردن",mail.outbox[0].body)
            self.assertIn("/my-events/",mail.outbox[0].body)
        self.assertEqual(Notification.objects.filter(notification_type=NotificationType.EVENT_REMINDER,email_sent=True).count(),1)

    def test_scheduler_dry_run_command(self):
        from django.core.management import call_command
        from io import StringIO
        EventPreference.objects.create(user=self.user,reminders_enabled=True)
        Favorite.objects.create(user=self.user,post=self.match)
        out=StringIO()
        count=Notification.objects.count()
        call_command("send_event_notifications","--dry-run","--user-id",str(self.user.pk),stdout=out)
        self.assertIn("DRY RUN",out.getvalue())
        self.assertIn("'reminders': 1",out.getvalue())
        self.assertEqual(Notification.objects.count(),count)
