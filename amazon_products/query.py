"""The URL of a search, and the resolution of its named filters through the filters a results page offers."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from urllib.parse import urlencode

from amazon_products.exceptions import FilterError
from amazon_products.locales.base import ProductsLocale, normalize_space
from amazon_products.models import FilterGroup, FilterOption, SearchQuery, Sort

logger = logging.getLogger(__name__)

#: The keys of the filter groups the named filters are resolved in. They are the same on all sites.
PRIME_GROUP = "p_85"
RATING_GROUP = "p_72"
BRAND_GROUP = "p_123"
CONDITION_GROUP = "p_n_condition-type"
DEALS_GROUP = "p_n_deal_type"
#: Filters by the name of a brand, for brands that :data:`BRAND_GROUP` does not list.
BRAND_NAME_KEY = "p_89"
PRICE_KEY = "p_36"
SELLER_KEY = "p_6"
NODE_KEY = "n"


@dataclass(frozen=True)
class NamedFilter:
    """A filter of a :class:`SearchQuery` that is resolved through the filters of a results page."""

    #: How the filter is named in messages, e.g. ``--brand Anker``.
    name: str
    #: The key of the group the filter is looked up in, or ``None`` to look it up by the group's title.
    group_key: str | None
    #: The title of the group to look the filter up in if :attr:`group_key` is ``None``.
    group_title: str | None
    matches: Callable[[FilterOption], bool]
    #: The ``rh`` value to use if the page does not offer the filter, or ``None`` to fail.
    fallback: str | None = None


def named_filters(query: SearchQuery, locale: ProductsLocale) -> list[NamedFilter]:
    """The filters of ``query`` that need the filters of a results page to be resolved."""
    filters: list[NamedFilter] = []
    if query.prime:
        filters.append(NamedFilter("--prime", PRIME_GROUP, None, lambda option: True))
    if query.min_rating is not None:
        stars = str(query.min_rating)
        filters.append(
            NamedFilter(f"--min-rating {stars}", RATING_GROUP, None, lambda option: option.label.startswith(stars))
        )
    if query.condition is not None:
        condition = query.condition
        filters.append(
            NamedFilter(
                f"--condition {condition.value}",
                CONDITION_GROUP,
                None,
                lambda option: locale.is_condition(option.label, condition),
            )
        )
    if query.deals:
        filters.append(NamedFilter("--deals", DEALS_GROUP, None, lambda option: True))
    for brand in query.brands:
        filters.append(
            NamedFilter(
                f"--brand {brand}",
                BRAND_GROUP,
                None,
                _label_is(brand),
                fallback=f"{BRAND_NAME_KEY}:{brand}",
            )
        )
    for group, label in query.filters:
        filters.append(NamedFilter(f"--filter {group}={label}", None, group, _label_is(label)))
    return filters


def _label_is(label: str) -> Callable[[FilterOption], bool]:
    wanted = normalize_space(label).casefold()
    return lambda option: option.label.casefold() == wanted


def resolve(named: NamedFilter, groups: list[FilterGroup]) -> str | None:
    """The ``rh`` value of a named filter, ``None`` if the groups do not offer it."""
    group = find_group(groups, named.group_key, named.group_title)
    if group is None:
        return None
    return next((option.value for option in group.options if named.matches(option)), None)


def find_group(groups: list[FilterGroup], key: str | None, title: str | None) -> FilterGroup | None:
    """The group with the key, or else the one with the title or key ``title`` (case-insensitive)."""
    for group in groups:
        if key is not None and group.key == key:
            return group
        if title is not None and normalize_space(title).casefold() in (group.title.casefold(), group.key.casefold()):
            return group
    return None


def unresolved_error(named: NamedFilter, groups: list[FilterGroup]) -> FilterError:
    """The error for a named filter the results page does not offer, with the options it offers instead."""
    group = find_group(groups, named.group_key, named.group_title)
    if group is None:
        titles = ", ".join(sorted({group.title for group in groups})) or "none"
        return FilterError(f"The results page offers no filter for {named.name}. Its filter groups are: {titles}.")
    labels = ", ".join(option.label for option in group.options)
    return FilterError(f"The results page offers no filter for {named.name}. {group.title} offers: {labels}.")


def fixed_refinements(query: SearchQuery) -> list[str]:
    """The ``rh`` values of ``query`` that need no results page: category node, price, sellers and raw values."""
    values = []
    if query.node:
        values.append(f"{NODE_KEY}:{query.node}")
    if query.min_price is not None or query.max_price is not None:
        values.append(f"{PRICE_KEY}:{_cents(query.min_price)}-{_cents(query.max_price)}")
    values.extend(f"{SELLER_KEY}:{seller}" for seller in query.sellers)
    values.extend(query.refinements)
    return values


def _cents(amount: Decimal | None) -> str:
    """An amount in cents, as the price filter takes it, or an empty string for no limit."""
    return "" if amount is None else str(int((amount * 100).to_integral_value()))


def merge_refinements(values: list[str]) -> str:
    """The ``rh`` parameter of ``key:value`` filters. Values of the same key are combined with ``|`` (any of)."""
    merged: dict[str, list[str]] = {}
    for item in values:
        key, separator, value = item.partition(":")
        if not separator or not key or not value:
            raise FilterError(f"{item!r} is not a filter value, which looks like p_123:3271.")
        for part in value.split("|"):
            if part not in merged.setdefault(key, []):
                merged[key].append(part)
    return ",".join(f"{key}:{'|'.join(parts)}" for key, parts in merged.items())


def search_url(base_url: str, query: SearchQuery, refinements: list[str], page: int = 1) -> str:
    """The URL of a results page of ``query`` with the ``rh`` values ``refinements``."""
    params: list[tuple[str, str]] = [("k", query.keywords)]
    if query.category:
        params.append(("i", query.category))
    if refinements:
        params.append(("rh", merge_refinements(refinements)))
    if query.sort is not None and query.sort is not Sort.RELEVANCE:
        params.append(("s", query.sort.value))
    if page > 1:
        params.append(("page", str(page)))
    return f"{base_url}/s?{urlencode(params)}"
