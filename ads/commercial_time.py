"""Calendar dates and half-day boundaries for Swedish advertising."""
from zoneinfo import ZoneInfo
from django.utils import timezone
STOCKHOLM = ZoneInfo("Europe/Stockholm")

def sweden_today():
    return timezone.localdate(timezone=STOCKHOLM)
