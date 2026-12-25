"""Event-specific metadata and exact occurrences, in Swedish local time."""
from datetime import datetime, timedelta, timezone as utc_timezone
from zoneinfo import ZoneInfo
from django.core.exceptions import ValidationError
from django.utils import timezone

SWEDEN = ZoneInfo("Europe/Stockholm")
EVENT_TYPES = (
    ("", "مشخص نشده"), ("family", "کودک و خانواده"), ("music", "کنسرت و موسیقی"),
    ("celebration", "جشن و گردهمایی"), ("culture", "هنر، فرهنگ و نمایشگاه"),
    ("sports", "ورزش و تفریح"), ("education", "آموزش و کارگاه"),
    ("community", "اجتماعی و انجمن‌ها"), ("other", "سایر"),
)
EVENT_LANGUAGES = (
    ("", "مشخص نشده"), ("fa", "فارسی"), ("sv", "سوئدی"), ("en", "انگلیسی"),
    ("multi-fa", "چندزبانه (شامل فارسی)"), ("multi", "چندزبانه"), ("other", "سایر"),
)
EVENT_COSTS = (("", "نامشخص"), ("free", "رایگان"), ("paid", "پولی"))

def today_in_sweden():
    return timezone.now().astimezone(SWEDEN).date()

def local_datetime(value):
    dt = datetime.strptime(value, "%Y-%m-%d %H:%M")
    if dt.strftime("%Y-%m-%d %H:%M") != value:
        raise ValueError("Invalid date format")
    aware = dt.replace(tzinfo=SWEDEN)
    # Reject nonexistent or ambiguous times on DST transitions.
    alternate = dt.replace(tzinfo=SWEDEN, fold=1)
    if (aware.utcoffset() != alternate.utcoffset() or
            aware.astimezone(utc_timezone.utc).astimezone(SWEDEN).replace(tzinfo=None) != dt):
        raise ValueError("Ambiguous Swedish local time")
    return aware

def validate_sessions(value):
    if not isinstance(value, list) or len(value) > 60:
        raise ValidationError("حداکثر ۶۰ نوبت مجاز است.")
    seen = set()
    for item in value:
        try:
            if not isinstance(item, dict) or set(item) != {"start", "end"}:
                raise ValueError()
            start, end = local_datetime(item["start"]), local_datetime(item["end"])
            if end <= start or end - start > timedelta(days=31) or item["start"] in seen:
                raise ValueError()
            seen.add(item["start"])
        except (ValueError, TypeError, KeyError):
            raise ValidationError("تاریخ و ساعت نوبت‌ها باید معتبر، بدون تکرار و با پایان پس از شروع باشند.")

def sessions_for(post):
    """Return parsed exact sessions or [] for legacy events."""
    value = post.event_sessions
    try:
        validate_sessions(value)
    except ValidationError:
        return []
    return sorted([(local_datetime(item["start"]), local_datetime(item["end"])) for item in value])

def event_overlaps(post, first, last, sessions=None):
    if sessions is None:
        sessions = sessions_for(post)
    if sessions:
        return any(start.date() <= last and (end - timedelta(microseconds=1)).date() >= first
                   for start, end in sessions)
    return bool(post.event_start_date and post.event_start_date <= last and
                (post.event_end_date or post.event_start_date) >= first)
