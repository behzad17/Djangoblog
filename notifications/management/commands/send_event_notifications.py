from django.core.management.base import BaseCommand
from notifications.event_notifications import send_event_notifications

class Command(BaseCommand):
    help = "Create in-app reminders and Thursday weekend recommendations for opted-in event users."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--user-id", type=int)

    def handle(self, *args, **options):
        summary = send_event_notifications(dry_run=options["dry_run"], user_id=options["user_id"])
        mode = "DRY RUN" if options["dry_run"] else "LIVE"
        self.stdout.write(self.style.SUCCESS(f"[{mode}] Event notifications: {summary}"))
