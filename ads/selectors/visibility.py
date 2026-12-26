from django.db.models import BooleanField, Case, F, IntegerField, Q, QuerySet, Value, When
from django.utils import timezone
from ads.commercial_time import STOCKHOLM, sweden_today
from ads.models import Ad

def paid_pro_q():
    return Q(plan="pro", is_editorial=False) & (Q(pro_until__isnull=True) | Q(pro_until__gte=sweden_today()))

def list_visible_ads() -> QuerySet[Ad]:
    today = sweden_today()
    now = timezone.now()
    featured = paid_pro_q() & Q(is_featured=True) & (Q(featured_from__isnull=True) | Q(featured_from__lte=now)) & (Q(featured_until__isnull=True) | Q(featured_until__gt=now))
    return Ad.objects.filter(is_active=True, is_approved=True).filter(
        Q(start_date__isnull=True) | Q(start_date__lte=today),
        Q(end_date__isnull=True) | Q(end_date__gte=today),
    ).annotate(
        is_currently_featured=Case(When(featured, then=True), default=False, output_field=BooleanField()),
        listing_rank=Case(When(featured, then=0), When(paid_pro_q(), then=1), When(is_editorial=True, then=2), default=3, output_field=IntegerField()),
        priority_value=Case(When(featured & Q(featured_priority__isnull=False), then=F("featured_priority")), default=999999, output_field=IntegerField()),
        full_details=Case(When(Q(is_editorial=True) | paid_pro_q(), then=True), default=False, output_field=BooleanField()),
    ).order_by("listing_rank", "priority_value", "-created_on", "-pk").select_related("category", "owner")

def list_publicly_visible_ads() -> QuerySet[Ad]:
    return list_visible_ads().filter(url_approved=True)

def list_publicly_visible_pro_ads() -> QuerySet[Ad]:
    return list_publicly_visible_ads().filter(paid_pro_q())
