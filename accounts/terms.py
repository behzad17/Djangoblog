"""Record explicit acceptance separately from the browser-only guest notice."""
from django.utils import timezone

# Keep in sync with the published terms and static/js/terms-notice.js.
# Change this identifier when the terms materially change.
TERMS_VERSION = "2026-10-24"


def has_current_terms_acceptance(profile):
    return bool(
        profile
        and profile.terms_accepted_version == TERMS_VERSION
        and profile.terms_accepted_at
    )


def record_terms_acceptance(user):
    """Call only after explicit, validated acceptance of the current version."""
    from blog.models import UserProfile

    profile, _ = UserProfile.objects.get_or_create(user=user)
    if not has_current_terms_acceptance(profile):
        UserProfile.objects.filter(pk=profile.pk).update(
            terms_accepted_version=TERMS_VERSION,
            terms_accepted_at=timezone.now(),
        )
