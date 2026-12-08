from decimal import Decimal

from django import template
from django.utils.formats import number_format

register = template.Library()


@register.filter
def get_item(dictionary, key):
    return dictionary.get(key)


@register.filter
def money(value):
    """Format numbers with thousand separators (e.g. 25321.54 -> 25.321,54).

    Scoped to the finance dashboard: the global USE_THOUSAND_SEPARATOR stays
    off, so numbers elsewhere in the system are unaffected. Non-numeric values
    (names, CRM, blanks) are returned unchanged. Zero renders as an empty cell.
    """
    if isinstance(value, bool) or not isinstance(value, (Decimal, int, float)):
        return value
    if value == 0:
        return ""
    return number_format(value, decimal_pos=2, use_l10n=True, force_grouping=True)


@register.filter
def money_input(value):
    """Value for a cell's edit input: comma decimal, no grouping, blank for zero."""
    if isinstance(value, bool) or not isinstance(value, (Decimal, int, float)):
        return value
    if value == 0:
        return ""
    return number_format(value, decimal_pos=2, use_l10n=True, force_grouping=False)
