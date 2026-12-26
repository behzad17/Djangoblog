"""
Map blog post categories to related ad category slugs.

Add or update entries here when new blog categories are introduced.
Matching logic in ``ads.selectors.related`` reads from this module only.
"""

BLOG_TO_AD_CATEGORY_SLUGS: dict[str, list[str]] = {
    'platform-updates': [],
    'careers-economy': ['work-services', 'mozsh-zbn-o-dr'],
    'life-in-sweden': ['social-zendegi', 'food-restaurant', 'leisure', 'arts-culture', 'shops-shopping', 'transport-moving'],
    'law-integration': ['legal-financial', 'social-zendegi', 'iran-services'],
    'skills-learning': ['work-services', 'mozsh-zbn-o-dr'],
    'events-announcements': ['leisure', 'arts-culture', 'food-restaurant', 'travel-accommodation'],
    'photo-gallery': ['arts-culture'],
    'public-services': ['legal-financial', 'health-welfare'],
    'stories-experiences': ['social-zendegi', 'leisure', 'arts-culture'],
    'community-engagement': ['social-zendegi'],
}
