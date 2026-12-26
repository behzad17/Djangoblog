from urllib.parse import urlsplit

from django.core.paginator import Paginator
from django.db.models import Case, CharField, F, Q, Value, When
from django.db.models.functions import Coalesce
from django.shortcuts import render
from django.utils import timezone

from ads.config.subcategories import SUBCATEGORIES
from ads.selectors.directory_search import CITY_NAMES, EXTRA_CITY_ALIASES, city_key
from codestar.city_search import CITY_ALIASES
from ads.selectors.visibility import list_visible_ads
from codestar.search_text import normalize_search_text, search_matches
from related_links.models import RelatedLink

from .models import Post
from .templatetags.event_display import event_card_city


SECTIONS = (
    ('posts', 'مطالب'),
    ('events', 'رویدادها'),
    ('ads', 'مشاغل و خدمات'),
    ('links', 'لینک‌های مفید'),
)
EVENT_CATEGORY = 'events-announcements'
CITY_SPELLINGS = {}
for city_names in (*CITY_ALIASES.values(), *EXTRA_CITY_ALIASES):
    CITY_SPELLINGS.setdefault(city_names[0], set()).update(city_names)


def ranked_results(rows, terms, fields, ordering, *, include_services=False):
    """Match every term across the public fields, with title matches first."""
    relevant = Q()
    title_match = Q()
    for index, term in enumerate(terms):
        canonical_city = CITY_NAMES.get(city_key(term))
        spellings = {normalize_search_text(term)}
        spellings.update(
            normalize_search_text(alias) for alias in CITY_SPELLINGS.get(canonical_city, ())
        )
        rows, matches = search_matches(
            rows, fields, sorted(spellings), alias_prefix=f'global_term_{index}',
        )
        term_match = Q()
        for match in matches:
            term_match |= match
        if include_services:
            needle = normalize_search_text(term)
            for category, services in SUBCATEGORIES.items():
                matching = [
                    key for key, label in services.items()
                    if needle in normalize_search_text(label)
                ]
                if matching:
                    term_match |= Q(category__slug=category, subcategory__in=matching)

        relevant &= term_match
        title_match &= matches[0]
    return rows.filter(relevant).order_by(
        Case(When(title_match, then=0), default=1), *ordering,
    )


def search_sections(terms, archive):
    posts = Post.objects.filter(status=1, is_deleted=False).exclude(
        slug__isnull=True,
    ).exclude(slug='').select_related('category')
    events = posts.filter(
        category__slug=EVENT_CATEGORY, event_start_date__isnull=False,
    ).alias(event_finish=Coalesce('event_end_date', 'event_start_date'))
    today = timezone.localdate()
    if archive:
        events = events.filter(event_finish__lt=today)
        event_order = ('-event_start_date', '-pk')
    else:
        events = events.filter(event_finish__gte=today)
        event_order = ('event_start_date', 'pk')

    return {
        'posts': ranked_results(
            posts.exclude(category__slug=EVENT_CATEGORY), terms,
            ('title', 'excerpt', 'content'), ('-created_on', '-pk'),
        ),
        'events': ranked_results(
            events, terms,
            ('title', 'event_city', 'event_location', 'excerpt', 'content'), event_order,
        ),
        'ads': ranked_results(
            list_visible_ads().exclude(slug='').alias(
                public_short_description=Case(
                    When(plan='pro', then=F('short_description')),
                    default=Value(''), output_field=CharField(),
                )
            ), terms,
            ('title', 'city', 'category__name', 'subcategory', 'public_short_description'), ('-created_on', '-pk'),
            include_services=True,
        ),
        'links': ranked_results(
            RelatedLink.objects.filter(is_active=True, category__is_active=True)
            .select_related('category'), terms,
            ('title', 'source_name', 'short_description', 'description',
             'category__name_fa', 'category__name_en', 'url'), ('order', '-created_on', 'pk'),
        ),
    }


def public_website(url):
    try:
        parts = urlsplit(url)
        if parts.scheme in {'http', 'https'} and parts.hostname:
            return url, parts.hostname
    except ValueError:
        pass
    return '', ''


def site_search(request):
    query = request.GET.get('q', '')[:200].strip()
    section = request.GET.get('section', 'all')
    if section not in dict(SECTIONS):
        section = 'all'
    archive = section == 'events' and request.GET.get('archive') == '1'
    terms = [term for term in query.split() if normalize_search_text(term)]
    if not terms:
        return render(request, 'blog/site_search.html')

    # Preserve known multiword city spellings as one search term.
    if city_key(query) in CITY_NAMES:
        terms = [query]
    sources = search_sections(terms, archive)
    page_number = request.GET.get('page')
    groups = []
    for key, label in SECTIONS:
        page = Paginator(sources[key], 12 if section == key else 3).get_page(
            page_number if section == key else 1,
        )
        group = {'key': key, 'label': label, 'count': page.paginator.count}
        if section == key or (section == 'all' and group['count']):
            group['page'] = page
            for item in page:
                if key == 'events':
                    item.search_city = event_card_city(item)
                elif key == 'links':
                    item.search_url, item.search_domain = public_website(item.url)
                elif key == 'ads' and item.url_approved:
                    item.search_url, _ = public_website(item.target_url)
        groups.append(group)

    return render(request, 'blog/site_search.html', {
        'query': query,
        'section': section,
        'archive': archive,
        'groups': groups,
        'total_count': sum(group['count'] for group in groups),
    })
