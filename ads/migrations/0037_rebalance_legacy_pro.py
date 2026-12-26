"""One-time classification of legacy Peyvand-owned listings.

The commercial target is approximate: never revoke protected advertising
benefits simply to hit a percentage. Existing editorial and Free ads, and
listings outside the current publication window, are deliberately untouched.
"""
from collections import Counter, defaultdict, deque
from datetime import datetime
from zoneinfo import ZoneInfo

from django.db import migrations
from django.db.models import Q


def completeness(ad):
    """Rank by published information completeness, not asserted quality."""
    return (
        2 * bool(ad["short_description"].strip())
        + 3 * bool(ad["phone"].strip())
        + 2 * bool(ad["address"].strip() or ad["postal_address"].strip())
        + bool(ad["city"].strip())
        + 2 * bool(ad["url_approved"] and ad["target_url"])
        + 2 * bool(ad["image"])
        + bool(ad["social_urls_approved"] and ad["website_url"])
        + bool(ad["social_urls_approved"] and (ad["instagram_url"] or ad["telegram_url"]))
    )


def plan_rebalance(apps, alias, *, today=None, lock=False):
    Ad = apps.get_model("ads", "Ad")
    Order = apps.get_model("ads", "AdvertisingOrder")
    User = apps.get_model("auth", "User")
    today = today or datetime.now(ZoneInfo("Europe/Stockholm")).date()

    # Match the currently published directory population, including cards whose
    # external link still awaits URL approval. Expired and scheduled ads are
    # deliberately excluded rather than repurposed.
    current = Ad.objects.using(alias).filter(
        plan="pro", is_editorial=False, is_active=True, is_approved=True,
    ).filter(
        Q(pro_until__isnull=True) | Q(pro_until__gte=today),
        Q(start_date__isnull=True) | Q(start_date__lte=today),
        Q(end_date__isnull=True) | Q(end_date__gte=today),
    ).order_by("pk")
    if lock:
        current = current.select_for_update()
    rows = list(current.values(
        "pk", "owner_id", "category_id", "is_featured", "featured_from",
        "featured_until", "pro_until", "end_date", "pro_requested",
        "pro_requested_at", "short_description", "phone", "address",
        "postal_address", "city", "url_approved", "target_url", "image",
        "social_urls_approved", "website_url", "instagram_url", "telegram_url",
    ))
    ids = {row["pk"] for row in rows}
    editor_ids = set(User.objects.using(alias).filter(
        username__iexact="BJBenny",
    ).values_list("pk", flat=True))
    # Even a closed commercial order can represent a past purchase. In the
    # absence of separate payment records, protect it rather than guessing.
    order_ids = set(Order.objects.using(alias).filter(
        ad_id__in=ids, package__kind__in=("pro", "featured"),
    ).values_list("ad_id", flat=True))

    protected = set()
    eligible = []
    for row in rows:
        if (
            row["owner_id"] not in editor_ids
            or row["pk"] in order_ids
            or row["is_featured"]
            or row["featured_from"] is not None
            or row["featured_until"] is not None
            or row["pro_until"] is not None
            or row["end_date"] is not None
            or row["pro_requested"]
            or row["pro_requested_at"] is not None
        ):
            protected.add(row["pk"])
        else:
            eligible.append(row)

    # Round up so the target never falls below 30%; protected ads may raise it.
    target = (3 * len(rows) + 9) // 10
    keep = set(protected)
    counts = Counter(row["category_id"] for row in rows if row["pk"] in protected)
    pools = defaultdict(deque)
    for row in sorted(eligible, key=lambda a: (-completeness(a), -a["pk"])):
        pools[row["category_id"]].append(row)
    while len(keep) < target and pools:
        category = min(
            pools,
            key=lambda cat: (counts[cat], -completeness(pools[cat][0]), cat),
        )
        row = pools[category].popleft()
        keep.add(row["pk"])
        counts[category] += 1
        if not pools[category]:
            del pools[category]

    convert = sorted(row["pk"] for row in eligible if row["pk"] not in keep)
    return {
        "total": len(rows),
        "target": target,
        "protected": sorted(protected),
        "keep": sorted(keep),
        "convert": convert,
    }


def rebalance_legacy_pro(apps, schema_editor):
    alias = schema_editor.connection.alias
    Ad = apps.get_model("ads", "Ad")
    plan = plan_rebalance(apps, alias, lock=True)
    # No content or commercial fields are rewritten. Only the editorial
    # classification changes, preserving the existing full-detail page.
    changed = Ad.objects.using(alias).filter(
        pk__in=plan["convert"], plan="pro", is_editorial=False,
    ).update(is_editorial=True)
    print(
        f"\nPeyvand Pro rebalance: total={plan['total']}, "
        f"target={plan['target']}, protected={len(plan['protected'])}, "
        f"kept={len(plan['keep'])}, converted={changed}."
    )
    print(f"Peyvand Pro rebalance converted IDs: {plan['convert']}")


class Migration(migrations.Migration):
    dependencies = [("ads", "0036_ad_revision")]
    # Intentionally irreversible automatically: blindly reverting editorial
    # flags after subsequent admin changes would risk changing paid placements.
    operations = [migrations.RunPython(rebalance_legacy_pro)]
