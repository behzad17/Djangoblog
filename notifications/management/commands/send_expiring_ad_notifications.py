from django.core.management.base import BaseCommand
from django.utils import timezone
from ads.commercial_time import STOCKHOLM, sweden_today
from ads.models import Ad

from notifications.tasks import send_expiring_ad_notifications, send_stale_ad_review_reminders


class Command(BaseCommand):
    help = 'Downgrade expired plans and send 7- and 1-day warnings.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Print actions without creating notifications or sending email.',
        )
        parser.add_argument(
            '--days',
            type=int,
            default=None,
            help='Days before expiration to warn (default: 7 and 1).',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        days = options['days']
        if not dry_run:
            Ad.objects.filter(plan='pro', is_editorial=False, pro_until__lt=sweden_today()).update(plan='free', is_featured=False, featured_from=None, featured_until=None, featured_priority=None, pro_requested=False, pro_started_at=None)
            Ad.objects.filter(is_featured=True, featured_until__lte=timezone.now()).update(is_featured=False, featured_from=None, featured_until=None, featured_priority=None)
        for days in ([days] if days is not None else [7, 1]):
            self.report(days, dry_run)
        if options["days"] is None:
            self.stdout.write(f"Stale ad review reminders: {send_stale_ad_review_reminders(dry_run=dry_run)}")

    def report(self, days, dry_run):
        summary = send_expiring_ad_notifications(days=days, dry_run=dry_run)

        mode = 'DRY RUN' if dry_run else 'LIVE'
        self.stdout.write(
            self.style.NOTICE(
                f'[{mode}] Ad expiration warnings ({days} days): '
                f'{summary["candidates"]} candidate(s), '
                f'{summary["sent"]} would send/send, '
                f'{summary["skipped_dedup"]} skipped (duplicate), '
                f'{summary["skipped_no_owner"]} skipped (no owner).'
            )
        )

