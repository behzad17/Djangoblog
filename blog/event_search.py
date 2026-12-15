from datetime import timedelta

from django.db.models import Q
from django.db.models.functions import Coalesce
from django.utils import timezone

from codestar.city_search import CITY_ALIASES, CITY_KEYS
from codestar.search_text import normalize_search_text, search_matches
from .templatetags.event_display import event_card_city


# Swedish places Å, Ä and Ö after Z, in that order.
SWEDISH_SORT_ORDER = str.maketrans('åäö', '{|}')


def filter_events(posts, params):
    today = timezone.localdate()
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

    if period == 'archive':
        posts = posts.filter(event_finish__lt=today).order_by('-event_start_date', '-pk')
    else:
        posts = posts.filter(event_finish__gte=today).order_by('event_start_date', 'pk')
        if period == 'week':
            posts = posts.filter(event_start_date__lte=today + timedelta(days=6 - today.weekday()))
        elif period == 'month':
            next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
            posts = posts.filter(event_start_date__lt=next_month)
        else:
            period = ''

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

    return posts, {'q': query, 'city': city_key, 'address': address, 'when': period}, city_options
