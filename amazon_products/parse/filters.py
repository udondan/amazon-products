"""The filters of a search results page, the search aliases of the departments and the sort orders."""

import re
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup, Tag

from amazon_products.models import Category, FilterGroup, FilterOption
from amazon_products.parse import selectors
from amazon_products.parse.util import attr_of, text_of

#: The ``value`` of an option of the search alias dropdown, e.g. ``search-alias=electronics``.
SEARCH_ALIAS = re.compile(r"search-alias=(?P<alias>[\w-]+)")
#: The value of an option ID (``p_123/3271``) that is no filter value but a position, e.g. of the price buckets.
POSITIONAL_VALUE = re.compile(r"dynamic-picker-\d+")


def parse_filters(soup: BeautifulSoup) -> list[FilterGroup]:
    """All filter groups of a results page, in the order of the page. Groups without options are left out."""
    root = soup.select_one(selectors.FILTERS)
    if root is None:
        return []
    groups = []
    seen: set[str] = set()
    for tag in root.select(f"{selectors.FILTER_GROUP_TITLE}, {selectors.FILTER_GROUP_CONTAINER}"):
        key, title = _group_of(tag)
        if title is None or key in seen:
            continue
        seen.add(key)
        options = [option for li in root.select(f"li[id^='{key}/']") if (option := _parse_option(li, key)) is not None]
        if options:
            groups.append(FilterGroup(key=key, title=title, options=options))
    return groups


def _group_of(tag: Tag) -> tuple[str, str | None]:
    """The key and title of a group, by its title element (``KEY-title``) or its container (``filter-KEY``)."""
    tag_id = str(tag["id"])
    if tag_id.startswith("filter-"):
        return tag_id.removeprefix("filter-"), text_of(tag.select_one(selectors.FILTER_GROUP_HEADING))
    key = tag_id.removesuffix("-title")
    return key, text_of(tag) or key


def _parse_option(li: Tag, key: str) -> FilterOption | None:
    link = li.select_one(selectors.FILTER_OPTION_LINK)
    label = text_of(link if link is not None else li)
    value = str(li["id"]).split("/", 1)[1]
    if POSITIONAL_VALUE.fullmatch(value):
        found = _value_of_link(link, key)
        if found is None:
            return None
        value = found
    if not label:
        return None
    active = (
        link is None or attr_of(link, "aria-current") == "true" or bool(li.select_one(selectors.FILTER_OPTION_CHECKED))
    )
    return FilterOption(label=label, value=f"{key}:{value}", active=active)


def _value_of_link(link: Tag | None, key: str) -> str | None:
    """The value of the group ``key`` in the ``rh`` parameter of an option's link, e.g. ``500-1000`` of a price
    bucket. ``None`` if the link does not apply such a value, as the link of an active option removes it."""
    href = attr_of(link, "href")
    if href is None:
        return None
    for rh in parse_qs(urlparse(href).query).get("rh", []):
        for part in rh.split(","):
            name, _, value = part.partition(":")
            if name == key and value:
                return value
    return None


def parse_categories(soup: BeautifulSoup) -> list[Category]:
    """The search aliases of the departments, as offered by the search box."""
    categories = []
    for option in soup.select(selectors.SEARCH_CATEGORIES):
        match = SEARCH_ALIAS.fullmatch(attr_of(option, "value") or "")
        name = text_of(option)
        if match and name:
            categories.append(Category(alias=match.group("alias"), name=name))
    return categories


def parse_sorts(soup: BeautifulSoup) -> list[str]:
    """The values of the sort orders the page offers, see :class:`amazon_products.models.Sort`."""
    return [value for option in soup.select(selectors.SEARCH_SORTS) if (value := attr_of(option, "value"))]
