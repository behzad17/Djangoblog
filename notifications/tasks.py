import logging
from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from ads.commercial_time import STOCKHOLM, sweden_today

from ads.models import Ad

from .constants import NotificationType
from .dispatchers import notify_ad_expiring
from .services import NotificationService
from .weekly_digest import (
    build_weekly_digest_email_context,
    build_weekly_digest_stats,
    get_weekly_digest_period,
    get_weekly_digest_recipients,
    is_weekly_digest_send_day,
)

User = get_user_model()
logger = logging.getLogger(__name__)

# Re-exported for tests and management command output.
__all__ = [
    'build_weekly_digest_stats',
    'get_weekly_digest_period',
    'get_weekly_digest_recipients',
    'is_weekly_digest_send_day',
    'send_weekly_digest',
]


def get_expiring_ads(days=7):
    """Return active approved ads expiring in exactly ``days`` from today."""
    target_date = sweden_today() + timedelta(days=days)
    return (
        Ad.objects.filter(
            is_approved=True,
            is_active=True,
            owner__isnull=False,
        )
        .filter(Q(end_date=target_date) | Q(plan='pro', is_editorial=False, pro_until=target_date) | Q(is_featured=True, plan='pro', is_editorial=False, featured_until__gte=datetime.combine(target_date, time.min, STOCKHOLM), featured_until__lt=datetime.combine(target_date+timedelta(days=1), time.min, STOCKHOLM)))
        .select_related('owner')
        .order_by('id')
    )


def send_expiring_ad_notifications(*, days=7, dry_run=False):
    """
    Notify ad owners that their ad expires in ``days`` days.

    Returns a summary dict for logging and management command output.
    """
    ads = list(get_expiring_ads(days=days))
    summary = {
        'days': days,
        'candidates': len(ads),
        'sent': 0,
        'skipped_dedup': 0,
        'skipped_no_owner': 0,
        'dry_run': dry_run,
    }

    for ad in ads:
        if not ad.owner_id:
            summary['skipped_no_owner'] += 1
            continue

        target = sweden_today() + timedelta(days=days)
        kinds = []
        if ad.end_date == target:
            kinds.append('publication')
        if ad.is_paid_pro and ad.pro_until == target:
            kinds.append('pro')
        if ad.is_featured and ad.featured_until and timezone.localtime(ad.featured_until, STOCKHOLM).date() == target:
            kinds.append('featured')
        if not kinds:
            continue
        dedup_key = f'ad:{ad.id}:expiring:{target}:{days}:{",".join(kinds)}'
        if NotificationService._dedup_exists(
            ad.owner,
            NotificationType.AD_EXPIRING,
            dedup_key,
        ):
            summary['skipped_dedup'] += 1
            continue

        if dry_run:
            summary['sent'] += 1
            continue

        notification = notify_ad_expiring(ad, days=days, dedup_key=dedup_key, kinds=kinds)
        if notification is not None:
            summary['sent'] += 1

    return summary


def send_stale_ad_review_reminders(*, dry_run=False):
    """Ask owners to review business contact information every six months."""
    cutoff = timezone.now() - timedelta(days=180)
    candidates = Ad.objects.filter(is_active=True, is_approved=True, owner__isnull=False).filter(
        Q(last_reviewed_at__lte=cutoff) | Q(last_reviewed_at__isnull=True, created_on__lte=cutoff)
    ).filter(Q(end_date__isnull=True) | Q(end_date__gte=sweden_today())).select_related("owner")
    count = 0
    for ad in candidates:
        reference = ad.last_reviewed_at or ad.created_on
        # A fresh reminder each six months until information is reviewed.
        period = (timezone.now() - reference).days // 180
        key = f"ad:{ad.pk}:review:{reference.date()}:{period}"
        if NotificationService._dedup_exists(ad.owner, NotificationType.AD_EXPIRING, key):
            continue
        if dry_run:
            count += 1
            continue
        from django.urls import reverse
        message = f"لطفاً اطلاعات تماس، نشانی و لینک‌های آگهی «{ad.title}» را بررسی و در صورت نیاز به‌روزرسانی کنید."
        notification = NotificationService.notify(recipient=ad.owner, notification_type=NotificationType.AD_EXPIRING,
            title="یادآوری بازبینی اطلاعات آگهی", message=message, url=reverse("ads:my_ads"),
            metadata={"ad_id": ad.pk, "review": True}, send_email=False, dedup_key=key)
        if notification is not None:
            count += 1
    return count


def send_weekly_digest(*, dry_run=False, user_id=None):
    """
    Send the weekly digest email to opted-in users.

    Email-only: no in-app Notification rows are created.
    Sends on Friday only (local timezone); other days exit without sending.
    """
    today = timezone.localdate()
    if not is_weekly_digest_send_day(today):
        logger.info(
            'Skipping weekly digest: today is %s (%s); digest sends on Friday only.',
            today.isoformat(),
            today.strftime('%A'),
        )
        return {
            'skipped_weekday': True,
            'weekday': today.strftime('%A'),
            'period_start': None,
            'period_end': None,
            'recipients': 0,
            'sent': 0,
            'skipped_preference': 0,
            'dry_run': dry_run,
            'stats': None,
        }

    period_start, period_end = get_weekly_digest_period()
    stats = build_weekly_digest_stats(period_start, period_end)
    recipients = list(get_weekly_digest_recipients(user_id=user_id))

    summary = {
        'skipped_weekday': False,
        'weekday': today.strftime('%A'),
        'period_start': period_start.isoformat(),
        'period_end': period_end.isoformat(),
        'recipients': len(recipients),
        'sent': 0,
        'skipped_preference': 0,
        'dry_run': dry_run,
        'stats': stats,
    }

    email_context = build_weekly_digest_email_context(period_start, period_end)

    for user in recipients:
        preferences = getattr(user, 'notification_preferences', None)
        if preferences is None or not preferences.weekly_digest:
            summary['skipped_preference'] += 1
            continue

        if dry_run:
            summary['sent'] += 1
            continue

        sent = NotificationService.send_email_only(
            recipient=user,
            notification_type=NotificationType.WEEKLY_DIGEST,
            email_context=email_context,
        )
        if sent:
            summary['sent'] += 1

    return summary


def backfill_notification_preferences(*, dry_run=False):
    """
    Create ``NotificationPreference`` rows for users that do not have one.

    Safe to run multiple times; idempotent.
    """
    users_without = User.objects.filter(notification_preferences__isnull=True).order_by('id')
    skipped = User.objects.filter(notification_preferences__isnull=False).count()
    created = 0

    for user in users_without.iterator():
        if dry_run:
            created += 1
            continue
        NotificationService.get_or_create_preferences(user)
        created += 1

    return {
        'created': created,
        'skipped': skipped,
        'dry_run': dry_run,
    }

