"""Generate private in-app alerts and optional verified-address emails."""
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.urls import reverse

from blog.event_schedule import sessions_for, today_in_sweden
from blog.models import EventPreference
from blog.my_events import overlapping_events, matches_preferences, public_events, weekend_dates
from .constants import NotificationType
from .email import build_site_url
from .services import NotificationService

def reminder_for(post, tomorrow):
    """Only remind for a verified session or the recorded first date."""
    sessions = sessions_for(post)
    if sessions:
        return [start.strftime("%H:%M") for start, _ in sessions if start.date() == tomorrow]
    return [""] if post.event_start_date == tomorrow else []

def candidate_notifications(preferences, today, weekend_candidates):
    if preferences.reminders_enabled:
        tomorrow = today + timedelta(days=1)
        posts = public_events().filter(
            favorite__user_id=preferences.user_id, event_start_date__lte=tomorrow,
            event_finish__gte=tomorrow,
        )
        for post in posts:
            times = reminder_for(post, tomorrow)
            if times:
                message = f"رویداد ذخیره‌شده «{post.title}» فردا برگزار می‌شود."
                if any(times):
                    message += " ساعت " + "، ".join(times) + " (به وقت سوئد)."
                else:
                    message += " ساعت برنامه را در صفحه رویداد بررسی کنید."
                yield {
                    "notification_type": NotificationType.EVENT_REMINDER,
                    "title": "یادآوری رویداد ذخیره‌شده",
                    "message": message,
                    "url": post.get_absolute_url(),
                    "dedup_key": f"event:{post.pk}:reminder:{tomorrow.isoformat()}",
                }
    if preferences.weekend_digest_enabled and today.weekday() == 3:
        first, _ = weekend_dates(today)
        matches = [post for post in weekend_candidates if matches_preferences(post, preferences)]
        if matches:
            titles = "؛ ".join(post.title for post in matches[:5])
            rest = f" و {len(matches) - 5} برنامه دیگر" if len(matches) > 5 else ""
            yield {
                "notification_type": NotificationType.EVENT_WEEKEND,
                "title": "پیشنهادهای آخر هفته شما",
                "message": f"{len(matches)} برنامه مطابق علایق شما: {titles}{rest}.",
                "url": reverse("my_events") + "#weekend",
                "dedup_key": f"event:weekend:{first.isoformat()}",
            }

def send_event_notifications(*, dry_run=False, user_id=None, today=None):
    today = today or today_in_sweden()
    summary = {"eligible_users": 0, "reminders": 0, "weekend": 0, "duplicates": 0}
    preferences = EventPreference.objects.filter(user__is_active=True).filter(
        Q(reminders_enabled=True) | Q(weekend_digest_enabled=True)
    )
    if user_id is not None:
        preferences = preferences.filter(user_id=user_id)
    first, last = weekend_dates(today)
    weekend = overlapping_events(first, last) if today.weekday() == 3 else []
    weekend.sort(key=lambda post: (post.event_start_date, post.pk))
    for pref_id in preferences.values_list("pk", flat=True).iterator():
        # Serialize notifications for the same recipient across scheduler retries
        # and recheck opt-in inside the transaction before creating anything.
        with transaction.atomic():
            pref = EventPreference.objects.select_for_update().select_related("user").filter(pk=pref_id).first()
            if pref is None or not pref.user.is_active or not (pref.reminders_enabled or pref.weekend_digest_enabled):
                continue
            summary["eligible_users"] += 1
            for item in candidate_notifications(pref, today, weekend):
                if NotificationService._dedup_exists(pref.user, item["notification_type"], item["dedup_key"]):
                    summary["duplicates"] += 1
                    continue
                key = "reminders" if item["notification_type"] == NotificationType.EVENT_REMINDER else "weekend"
                if dry_run:
                    summary[key] += 1
                elif NotificationService.notify(
                    recipient=pref.user, send_email=pref.emails_enabled,
                    email_template="event_notice", email_subject=item["title"],
                    email_context={"notice_title": item["title"], "notice_message": item["message"],
                                   "cta_url": build_site_url(item["url"]), "cta_text": "مشاهده رویداد",
                                   "preferences_url": build_site_url(reverse("my_events") + "#event-preferences")},
                    **item,
                ):
                    summary[key] += 1
    return summary
