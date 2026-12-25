"""Private event dashboard and opt-in event notifications."""
from datetime import timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models.functions import Coalesce
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST, require_http_methods
from django.views.decorators.cache import never_cache

from codestar.city_search import CITY_ALIASES, CITY_KEYS
from codestar.search_text import normalize_search_text
from .event_schedule import EVENT_TYPES, event_overlaps, sessions_for, today_in_sweden
from .models import EventPreference, Favorite, Post
from .templatetags.event_display import event_card_city

MAX_CITIES = 12

def public_events():
    return Post.objects.filter(
        category__slug="events-announcements", status=1, is_deleted=False,
        event_start_date__isnull=False,
    ).exclude(slug="").select_related("category").alias(
        event_finish=Coalesce("event_end_date", "event_start_date")
    )

def city_key(post):
    label = event_card_city(post)
    normalized = normalize_search_text(label)
    return CITY_KEYS.get(normalized, normalized)

def city_options(previous=()):
    choices = {}
    for post in public_events().select_related(None).only("id", "event_city", "event_location").iterator():
        label = event_card_city(post)
        key = city_key(post)
        if key and label:
            choices[key] = CITY_ALIASES[key][0] if key in CITY_ALIASES else label
    # Retain saved legitimate choices when the city has no current event.
    for key in previous:
        if isinstance(key, str) and key:
            choices.setdefault(key, CITY_ALIASES[key][0] if key in CITY_ALIASES else key)
    return sorted(choices.items(), key=lambda item: item[1].casefold().translate(str.maketrans("åäö", "{|}")))

class EventPreferenceForm(forms.Form):
    cities = forms.MultipleChoiceField(choices=(), required=False, widget=forms.CheckboxSelectMultiple,
             label="شهرهای موردعلاقه")
    types = forms.MultipleChoiceField(choices=[pair for pair in EVENT_TYPES if pair[0]], required=False,
              widget=forms.CheckboxSelectMultiple, label="نوع برنامه‌های موردعلاقه")
    reminders_enabled = forms.BooleanField(required=False, label="یادآوری یک روز قبل از رویدادهای ذخیره‌شده")
    weekend_digest_enabled = forms.BooleanField(required=False, label="هر پنجشنبه پیشنهاد برنامه‌های آخر هفته")
    emails_enabled = forms.BooleanField(required=False, label="همین اعلان‌ها را به ایمیل تأییدشده من هم ارسال کنید")

    def __init__(self, *args, preferences=None, **kwargs):
        self.preferences = preferences
        if preferences and not kwargs.get("initial"):
            kwargs["initial"] = {name: getattr(preferences, name) for name in
                                 ("cities", "types", "reminders_enabled", "weekend_digest_enabled", "emails_enabled")}
        super().__init__(*args, **kwargs)
        self.fields["cities"].choices = city_options(preferences.cities if preferences else [])

    def clean_cities(self):
        value = self.cleaned_data["cities"]
        if len(set(value)) > MAX_CITIES:
            raise forms.ValidationError("حداکثر ۱۲ شهر انتخاب کنید.")
        return list(dict.fromkeys(value))

    def clean_types(self):
        return list(dict.fromkeys(self.cleaned_data["types"]))

def matches_preferences(post, preferences):
    return ((not preferences.cities or city_key(post) in preferences.cities) and
            (not preferences.types or post.event_type in preferences.types))

def weekend_dates(today):
    saturday = today + timedelta(days=(5 - today.weekday()) % 7)
    if today.weekday() == 6:
        saturday = today - timedelta(days=1)
    return saturday, saturday + timedelta(days=1)

def overlapping_events(first, last):
    candidates = public_events().filter(event_start_date__lte=last, event_finish__gte=first)
    return [post for post in candidates if event_overlaps(post, first, last)]

def next_date(post, today):
    sessions = sessions_for(post)
    if sessions:
        return next((max(start.date(), today) for start, end in sessions if end.date() >= today), post.event_start_date)
    return max(post.event_start_date, today)

@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def my_events(request):
    preferences = EventPreference.objects.filter(user=request.user).first()
    if request.method == "POST":
        form = EventPreferenceForm(request.POST, preferences=preferences)
        if form.is_valid():
            EventPreference.objects.update_or_create(user=request.user, defaults=form.cleaned_data)
            messages.success(request, "تنظیمات رویدادهای شما ذخیره شد.")
            return redirect("my_events")
    else:
        form = EventPreferenceForm(preferences=preferences)
    preferences = preferences or EventPreference(user=request.user)
    today = today_in_sweden()
    first, last = weekend_dates(today)
    saved = list(public_events().filter(favorite__user=request.user).order_by("event_start_date", "pk"))
    saved_ids = {post.pk for post in saved}
    saved_upcoming = [post for post in saved if event_overlaps(post, today, post.event_end_date or post.event_start_date)]
    saved_upcoming.sort(key=lambda post: (next_date(post, today), post.pk))
    archived = [post for post in saved if post not in saved_upcoming]
    weekend = sorted([post for post in overlapping_events(max(first, today), last) if matches_preferences(post, preferences)],
                     key=lambda post: (next_date(post, first), post.pk))[:20]
    return render(request, "blog/my_events.html", {
        "form": form, "saved_upcoming": saved_upcoming, "saved_archived": archived,
        "weekend_events": weekend, "saved_ids": saved_ids, "weekend_start": first, "weekend_end": last,
    })

@login_required
@require_POST
def set_event_saved(request, pk):
    post = get_object_or_404(public_events(), pk=pk)
    if request.POST.get("action") == "remove":
        Favorite.objects.filter(user=request.user, post=post).delete()
    elif request.POST.get("action") == "save":
        Favorite.objects.get_or_create(user=request.user, post=post)
    else:
        return HttpResponseBadRequest("Unknown action")
    return redirect("my_events")
