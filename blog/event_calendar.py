"""Public iCalendar downloads for published event posts."""
from datetime import timedelta, timezone
from django.http import HttpResponse, Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone as django_timezone
from django.views.decorators.http import require_safe
from .event_schedule import sessions_for
from .models import Post

def escape_ical(value):
    return str(value).replace("\\", "\\\\").replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n").replace(";", "\\;").replace(",", "\\,")

def fold_line(line):
    parts = []
    current = ""
    for char in line:
        if len((current + char).encode("utf-8")) > 75:
            parts.append(current)
            current = " "
        current += char
    parts.append(current)
    return "\r\n".join(parts)

@require_safe
def event_calendar(request, pk):
    post = get_object_or_404(Post, pk=pk, category__slug="events-announcements",
                             status=1, is_deleted=False, event_start_date__isnull=False)
    sessions = sessions_for(post)
    stamp = django_timezone.now().astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Peyvand//Events//FA", "CALSCALE:GREGORIAN"]
    url = request.build_absolute_uri(post.get_absolute_url())
    def add_event(index, dates, description):
        lines.extend(["BEGIN:VEVENT", f"UID:peyvand-{post.pk}-{index}@peyvand.se",
                      f"DTSTAMP:{stamp}", *dates,
                      "SUMMARY:" + escape_ical(post.title), "DESCRIPTION:" + escape_ical(description),
                      "LOCATION:" + escape_ical(", ".join(filter(None, [post.event_location, post.event_city]))),
                      "URL:" + url, "END:VEVENT"])
    selected = request.GET.get("session")
    if selected is not None:
        try:
            index = int(selected)
            if index < 0 or index >= len(sessions):
                raise ValueError()
        except (ValueError, TypeError):
            raise Http404("Unknown session")
    if sessions:
        for index, (start, end) in enumerate(sessions):
            if selected is not None and index != int(selected):
                continue
            dates = [f"DTSTART:{start.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}",
                     f"DTEND:{end.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}"]
            add_event(index, dates, url)
    else:
        end = (post.event_end_date or post.event_start_date) + timedelta(days=1)
        add_event(0, [f"DTSTART;VALUE=DATE:{post.event_start_date:%Y%m%d}", f"DTEND;VALUE=DATE:{end:%Y%m%d}"],
                  "بازه کلی ثبت‌شده؛ ساعت و نوبت‌های دقیق را از صفحه رویداد بررسی کنید.\n" + url)
    lines.append("END:VCALENDAR")
    response = HttpResponse("\r\n".join(map(fold_line, lines)) + "\r\n", content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="peyvand-event-{post.pk}.ics"'
    return response
