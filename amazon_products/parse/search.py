"""A search results page (``/s``)."""

import re

from bs4 import BeautifulSoup, Tag

from amazon_products.exceptions import PageStructureError
from amazon_products.locales.base import ProductsLocale
from amazon_products.models import Money, SearchPage, SearchResultItem
from amazon_products.parse import selectors
from amazon_products.parse.filters import parse_filters
from amazon_products.parse.util import attr_of, check_page, text_of

#: The unit of a unit price, e.g. ``/count)`` of ``(€2.75 /count)``.
UNIT = re.compile(r"/\s*(?P<unit>[^)]+?)\s*\)")
#: An ASIN, as in ``data-asin``.
ASIN = re.compile(r"[A-Z0-9]{10}")


def parse_search_page(soup: BeautifulSoup, url: str, page: int, base_url: str, locale: ProductsLocale) -> SearchPage:
    """Parse a results page.

    :param base_url: The site's base URL, for the URLs of the products.
    :raises PageStructureError: If the page has no results area.
    """
    check_page(soup, url)
    if soup.select_one(selectors.SEARCH_MAIN_SLOT) is None:
        raise PageStructureError("The page has no search results area", url, selectors.SEARCH_MAIN_SLOT)
    items: list[SearchResultItem] = []
    for tag in soup.select(selectors.SEARCH_RESULT):
        asin = attr_of(tag, "data-asin")
        if asin and ASIN.fullmatch(asin):
            items.append(parse_search_result(tag, asin, len(items) + 1, base_url, locale))
    total = locale.parse_total_results(text_of(soup.select_one(selectors.SEARCH_RESULT_INFO)))
    return SearchPage(
        url=url,
        page=page,
        items=items,
        filters=parse_filters(soup),
        total_results=total[0] if total else None,
        total_results_more=total[1] if total else False,
        has_next_page=soup.select_one(selectors.SEARCH_NEXT_PAGE) is not None,
    )


def parse_search_result(tag: Tag, asin: str, position: int, base_url: str, locale: ProductsLocale) -> SearchResultItem:
    """Parse one product of a results page."""
    item = SearchResultItem(
        asin=asin,
        title=_title(tag) or asin,
        url=f"{base_url}/dp/{asin}",
        position=position,
        sponsored=selectors.SEARCH_RESULT_SPONSORED_CLASS in (tag.get("class") or [])
        or tag.select_one(selectors.SEARCH_RESULT_SPONSORED) is not None,
        image_url=attr_of(tag.select_one(selectors.SEARCH_RESULT_IMAGE), "src"),
        price=locale.parse_money(text_of(tag.select_one(selectors.SEARCH_RESULT_PRICE))),
        rating=locale.parse_rating(text_of(tag.select_one(selectors.SEARCH_RESULT_RATING))),
        prime=tag.select_one(selectors.SEARCH_RESULT_PRIME) is not None,
        badges=_badges(tag),
        coupon=text_of(tag.select_one(selectors.SEARCH_RESULT_COUPON)),
        savings=_savings(tag),
        delivery=text_of(
            tag.select_one(selectors.SEARCH_RESULT_DELIVERY) or tag.select_one(selectors.SEARCH_RESULT_DELIVERY_RECIPE)
        ),
        other_offers=text_of(tag.select_one(selectors.SEARCH_RESULT_OTHER_OFFERS)),
    )
    item.list_price, item.list_price_label = _list_price(tag, locale)
    item.unit_price, item.unit = _unit_price(tag, locale)
    item.rating_count = _rating_count(tag, locale)
    item.bought_past_month = _bought_past_month(tag, locale)
    return item


def _list_price(tag: Tag, locale: ProductsLocale) -> tuple[Money | None, str | None]:
    """The crossed-out price and its label, e.g. ``RRP``."""
    list_price = tag.select_one(selectors.SEARCH_RESULT_LIST_PRICE)
    if list_price is None:
        return None, None
    label = locale.list_price_label(text_of(list_price.find_previous_sibling("span")))
    return locale.parse_money(text_of(list_price.select_one(selectors.PRICE_TEXT))), label


def _unit_price(tag: Tag, locale: ProductsLocale) -> tuple[Money | None, str | None]:
    """The unit price and its unit, e.g. ``count``."""
    unit_price = tag.select_one(selectors.SEARCH_RESULT_UNIT_PRICE)
    if unit_price is None:
        return None, None
    unit = UNIT.search(text_of(unit_price.parent) or "") if unit_price.parent is not None else None
    return locale.parse_money(text_of(unit_price.select_one(selectors.PRICE_TEXT))), unit.group(
        "unit"
    ) if unit else None


def _rating_count(tag: Tag, locale: ProductsLocale) -> int | None:
    links = tag.select(selectors.SEARCH_RESULT_RATING_COUNT)
    counts = (locale.parse_rating_count(attr_of(link, "aria-label")) for link in links)
    return next((count for count in counts if count is not None), None)


def _bought_past_month(tag: Tag, locale: ProductsLocale) -> str | None:
    texts = (text_of(span) for span in tag.select(selectors.SEARCH_RESULT_SECONDARY_TEXT))
    return next((text for text in texts if text and locale.is_bought_past_month(text)), None)


def _title(tag: Tag) -> str | None:
    """The title, with its second part that the page shows in a separate line."""
    title = text_of(tag.select_one(selectors.SEARCH_RESULT_TITLE))
    differentiators = text_of(tag.select_one(selectors.SEARCH_RESULT_TITLE_DIFFERENTIATORS))
    if title and differentiators:
        return f"{title} | {differentiators}"
    return title


def _badges(tag: Tag) -> list[str]:
    badges: list[str] = []
    for selector in selectors.SEARCH_RESULT_BADGES:
        for badge in tag.select(selector):
            text = text_of(badge)
            if text and text not in badges:
                badges.append(text)
    return badges


def _savings(tag: Tag) -> str | None:
    """Further savings such as ``Buy 4, save 5%``, with the highlighted label before them, if it says more."""
    highlight = tag.select_one(selectors.SEARCH_RESULT_SAVINGS)
    return text_of(highlight.parent) if highlight is not None and highlight.parent is not None else None
