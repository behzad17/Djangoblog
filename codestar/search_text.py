"""Shared search normalization for Persian and Latin text."""

from django.db.models import CharField, F, Q, Value
from django.db.models.functions import Replace

REPLACEMENTS = (('ي', 'ی'), ('ك', 'ک'), ('\u200c', ''), (' ', ''))


def normalize_search_text(value):
    for source, target in REPLACEMENTS:
        value = value.replace(source, target)
    return value.casefold()


def search_matches(queryset, fields, query, *, alias_prefix="section_search"):
    """Return substring predicates in field order for a string or normalized alternatives."""
    needles = [normalize_search_text(query)] if isinstance(query, str) else query
    aliases = {}
    matches = []
    for index, field in enumerate(fields):
        expression = F(field)
        for source, target in REPLACEMENTS:
            expression = Replace(expression, Value(source), Value(target), output_field=CharField())
        alias = f'{alias_prefix}_{index}'
        aliases[alias] = expression
        match = Q()
        for needle in needles:
            match |= Q(**{f'{alias}__icontains': needle})
        matches.append(match)
    return queryset.alias(**aliases), matches
