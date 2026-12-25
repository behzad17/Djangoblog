"""Presentation helpers for compact event cards."""
import re
from codestar.city_search import CITY_KEYS, CITY_ALIASES
from codestar.search_text import normalize_search_text
from ..event_schedule import sessions_for, today_in_sweden
from django import template

register = template.Library()


@register.filter
def event_card_city(post):
    city = getattr(post, "event_city", "")
    if city and city.strip():
        return city.strip()
    # Legacy records store city first, followed by a separated venue/address.
    location = (getattr(post, "event_location", "") or "").strip()
    parts = re.split(r"\s+[—–|]\s*|[,،;\n]", location)
    for part in parts:
        key = CITY_KEYS.get(normalize_search_text(part.strip()))
        if key:
            return CITY_ALIASES[key][0]
    # Known legacy venues from the existing event listings.
    venues = {"scandinavium": "Göteborg", "göteborgsdomkyrka": "Göteborg",
              "aviciiarena": "Stockholm", "abbathemuseum": "Stockholm"}
    first = parts[0].strip()
    return venues.get(normalize_search_text(first), first)

@register.filter
def event_times(post):
    return sessions_for(post)

@register.filter
def next_event_time(post):
    sessions = sessions_for(post)
    today = today_in_sweden()
    return next((start for start, end in sessions if end.date() >= today), None)


@register.filter
def event_map_query(post):
    city = event_card_city(post)
    if CITY_KEYS.get(normalize_search_text(city)) == "online":
        return ""
    location = (post.event_location or "").strip()
    if not location or normalize_search_text(location) == normalize_search_text(city):
        return ""
    return ", ".join(filter(None, [location, city, "Sweden"]))
