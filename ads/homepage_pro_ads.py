"""Six featured slots plus rotating paid Pro ads; Sweden-local time."""
from collections import defaultdict, deque
from datetime import timedelta
from zoneinfo import ZoneInfo
from django.utils import timezone
from ads.selectors.visibility import list_publicly_visible_pro_ads

HOMEPAGE_PRO_ADS_LIMIT = 12
HOMEPAGE_PRO_NEWEST_COUNT = 6  # compatibility; these slots are now featured
HOMEPAGE_PRO_ROTATING_COUNT = 6
HOMEPAGE_PRO_ROTATION_SECONDS = 12 * 3600
STOCKHOLM = ZoneInfo("Europe/Stockholm")

def rotation_bucket(now):
    local = now.astimezone(STOCKHOLM) - timedelta(hours=2)
    return local.date().toordinal() * 2 + int(local.hour >= 12)

def get_homepage_pro_ad_groups():
    now = timezone.now()
    bucket = rotation_bucket(now)
    ads = list(list_publicly_visible_pro_ads())
    featured = [ad for ad in ads if ad.is_currently_featured][:6]
    fixed_ids = {ad.pk for ad in featured}
    candidates = [ad for ad in ads if ad.pk not in fixed_ids]
    capacity = HOMEPAGE_PRO_ADS_LIMIT - len(featured)
    if len(candidates) <= capacity:
        return featured, candidates
    # New Pro gets priority at its first scheduled rotation, not permanently.
    eligible = [ad for ad in candidates if not ad.pro_started_at or rotation_bucket(ad.pro_started_at) < bucket]
    if len(eligible) < capacity:
        eligible += [ad for ad in candidates if ad not in eligible]
    fresh = [ad for ad in eligible if ad.pro_started_at and rotation_bucket(ad.pro_started_at) == bucket - 1]
    pool = sorted((ad for ad in eligible if ad not in fresh), key=lambda ad: ad.pk)
    if pool:
        offset = (bucket * capacity) % len(pool)
        pool = pool[offset:] + pool[:offset]
    # Spread categories in the rotating row while retaining the cyclic order.
    queues = defaultdict(deque)
    for ad in pool:
        queues[ad.category_id].append(ad)
    rotating = fresh[:capacity]
    while queues and len(rotating) < capacity:
        for category in list(queues):
            if len(rotating) == capacity:
                break
            rotating.append(queues[category].popleft())
            if not queues[category]:
                del queues[category]
    return featured, rotating

def get_homepage_pro_ads():
    featured, rotating = get_homepage_pro_ad_groups()
    return featured + rotating
