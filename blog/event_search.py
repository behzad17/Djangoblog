from datetime import date, timedelta
import calendar

from django.db.models import Q
from django.db.models.functions import Coalesce

from codestar.city_search import CITY_ALIASES, CITY_KEYS
from codestar.search_text import normalize_search_text, search_matches
from .templatetags.event_display import event_card_city
from .event_schedule import EVENT_TYPES, EVENT_LANGUAGES, EVENT_COSTS, event_overlaps, today_in_sweden, sessions_for


# Swedish places Å, Ä and Ö after Z, in that order.
SWEDISH_SORT_ORDER = str.maketrans('åäö', '{|}')


def filter_events(posts, params):
    today = today_in_sweden()
    period = params.get('when', '')
    city = params.get('city', '')[:120].strip()
    address = params.get('address', '')[:200].strip()
    if not normalize_search_text(address):
        address = ''
    query = params.get('q', '')[:200].strip()
    if not normalize_search_text(query):
        query = ''
    posts = posts.filter(event_start_date__isnull=False).alias(
        event_finish=Coalesce('event_end_date', 'event_start_date')
    )
    normalized_city = normalize_search_text(city)
    city_key = CITY_KEYS.get(normalized_city, normalized_city)
    cities = {}
    city_ids = []
    city_posts = posts.only('pk', 'event_city', 'event_location').select_related(None)
    for post in city_posts.order_by('pk').iterator():
        label = event_card_city(post)
        normalized = normalize_search_text(label)
        if not normalized:
            continue
        key = CITY_KEYS.get(normalized, normalized)
        cities.setdefault(key, CITY_ALIASES[key][0] if key in CITY_ALIASES else label)
        if key == city_key:
            city_ids.append(post.pk)

    city_options = sorted(
        cities.items(),
        key=lambda option: option[1].casefold().translate(SWEDISH_SORT_ORDER),
    )

    view = 'calendar' if params.get('view') == 'calendar' else ''
    try:
        month = date.fromisoformat(params.get('month', '') + '-01')
        if not 1900 <= month.year <= 2099:
            raise ValueError()
    except (ValueError, TypeError):
        month = today.replace(day=1)
    event_type = params.get("type", "")
    if event_type not in dict(EVENT_TYPES):
        event_type = ""
    language = params.get("language", "")
    if language not in dict(EVENT_LANGUAGES):
        language = ""
    cost = params.get("cost", "")
    if cost not in dict(EVENT_COSTS):
        cost = ""
    first = last = None
    if view == 'calendar':
        first, last = month, month.replace(day=calendar.monthrange(month.year, month.month)[1])
        posts = posts.order_by('event_start_date', 'pk')
        period = ''
    elif period == 'archive':
        posts = posts.filter(event_finish__lt=today).order_by('-event_start_date', '-pk')
    else:
        posts = posts.filter(event_finish__gte=today).order_by('event_start_date', 'pk')
        if period == 'today':
            first = last = today
        elif period == 'tomorrow':
            first = last = today + timedelta(days=1)
        elif period == 'weekend':
            first = today + timedelta(days=max(0, 5 - today.weekday()))
            last = today + timedelta(days=6 - today.weekday())
        elif period == 'week':
            first, last = today, today + timedelta(days=6 - today.weekday())
        elif period == 'month':
            first = today
            last = today.replace(day=calendar.monthrange(today.year, today.month)[1])
        else:
            period = ''
            first, last = today, date.max

    if first is not None:
        posts = posts.filter(event_start_date__lte=last, event_finish__gte=first)
        # Exact sessions supersede the broad legacy date range on day-specific searches.
        exact = posts.exclude(event_sessions=[]).only(
            "pk", "event_start_date", "event_end_date", "event_sessions"
        ).select_related(None)
        outside = [p.pk for p in exact.iterator() if not event_overlaps(p, first, last)]
        if outside:
            posts = posts.exclude(pk__in=outside)
    if event_type:
        posts = posts.filter(event_type=event_type)
    if cost:
        posts = posts.filter(event_cost=cost)
    if language:
        posts = posts.filter(event_language__in=["fa", "multi-fa"] if language == "fa" else [language])

    if city_key:
        posts = posts.filter(pk__in=city_ids)

    if query:
        posts, matches = search_matches(posts, ('title', 'event_city', 'event_location', 'content', 'excerpt'), query)
        condition = Q()
        for match in matches:
            condition |= match
        key = CITY_KEYS.get(normalize_search_text(query))
        if key:
            for alias in CITY_ALIASES[key]:
                # City aliases are stored in either the dedicated or legacy location field.
                condition |= Q(event_city__iexact=alias) | Q(event_location__istartswith=alias)
        posts = posts.filter(condition)

    if address:
        posts, (address_match,) = search_matches(
            posts, ('event_location',), address, alias_prefix='event_address_search'
        )
        posts = posts.filter(address_match)

    return posts, {'q': query, 'city': city_key, 'address': address, 'when': period,
                   'type': event_type, 'language': language, 'cost': cost,
                   'view': view, 'month': month.strftime('%Y-%m') if view else ''}, city_options

def monthly_calendar(posts, month_key):
    month = date.fromisoformat(month_key + "-01")
    today = today_in_sweden()
    events = [(post, sessions_for(post)) for post in posts]
    weeks = []
    for week in calendar.Calendar(firstweekday=0).monthdatescalendar(month.year, month.month):
        days = []
        for day in week:
            in_month = day.month == month.month
            entries = []
            if in_month:
                for post, sessions in events:
                    if event_overlaps(post, day, day, sessions):
                        times = [start.strftime("%H:%M") for start, end in sessions if start.date() == day]
                        entries.append({"post": post, "times": times})
            days.append({"date": day, "in_month": in_month, "today": day == today,
                         "events": [entry["post"] for entry in entries], "entries": entries})
        weeks.append(days)
    previous = (month - timedelta(days=1)).replace(day=1)
    following = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
    return weeks, previous.strftime("%Y-%m"), following.strftime("%Y-%m")
