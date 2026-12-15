from html import unescape

from django import template
from django.utils.html import strip_tags


register = template.Library()


@register.filter
def plain_text(value):
    """Remove literal and HTML-encoded tags from a text preview."""
    return strip_tags(unescape(value or "")).strip()
