"""The page of all offers of a product (``/gp/product/ajax/aodAjaxMain``)."""

import re
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup, Tag

from amazon_products.exceptions import PageStructureError
from amazon_products.locales.base import ProductsLocale
from amazon_products.models import Money, Offer, OffersPage
from amazon_products.parse import selectors
from amazon_products.parse.search import UNIT
from amazon_products.parse.util import attr_of, check_page, spoken_text_of, text_of

#: A space that the text of separate elements has before a period or comma, e.g. ``December 17 . Order``.
SPACE_BEFORE_PUNCTUATION = re.compile(r" ([.,])")


def parse_offers_page(soup: BeautifulSoup, url: str, locale: ProductsLocale) -> OffersPage:
    """Parse a page of the offers of a product.

    The featured offer is left out if it has no price, e.g. if Amazon features none.

    :raises PageStructureError: If the page is no page of offers.
    """
    check_page(soup, url)
    if soup.select_one(selectors.OFFERS_CONTAINER) is None:
        raise PageStructureError("The page lists no offers", url, selectors.OFFERS_CONTAINER)
    offers = [_offer(tag, locale) for tag in soup.select(selectors.OFFERS)]
    return OffersPage(
        url=url,
        title=text_of(soup.select_one(selectors.OFFERS_TITLE)),
        offers=[offer for offer in offers if offer.price is not None or not offer.featured],
        total_offers=locale.parse_int(attr_of(soup.select_one(selectors.OFFERS_TOTAL), "value")),
    )


def _offer(tag: Tag, locale: ProductsLocale) -> Offer:
    promotion_texts = (
        spoken_text_of(message, without_links=True) for message in tag.select(selectors.OFFER_PROMOTIONS)
    )
    offer = Offer(
        featured=attr_of(tag, "id") == selectors.OFFERS_FEATURED_ID,
        condition=text_of(tag.select_one(selectors.OFFER_CONDITION)),
        condition_comment=text_of(tag.select_one(selectors.OFFER_CONDITION_COMMENT)),
        ships_from=text_of(tag.select_one(selectors.OFFER_SHIPS_FROM)),
        delivery=_delivery(tag),
        prime=tag.select_one(selectors.OFFER_PRIME) is not None,
        promotions=[text for text in promotion_texts if text],
    )
    _read_prices(offer, tag, locale)
    offer.shipping = _shipping(tag, locale, offer.price.currency if offer.price else locale.currency)
    _read_seller(offer, tag, locale)
    return offer


def _delivery(tag: Tag) -> str | None:
    """The delivery promise, without the link to its details and the space before a period of its parts."""
    text = spoken_text_of(tag.select_one(selectors.OFFER_DELIVERY), without_links=True)
    return SPACE_BEFORE_PUNCTUATION.sub(r"\1", text) if text else None


def _read_prices(offer: Offer, tag: Tag, locale: ProductsLocale) -> None:
    offer.price = locale.parse_money(text_of(tag.select_one(selectors.OFFER_PRICE), separator=""))
    offer.list_price = locale.parse_money(text_of(tag.select_one(selectors.OFFER_LIST_PRICE)))
    if (unit_price := tag.select_one(selectors.OFFER_UNIT_PRICE)) is not None:
        offer.unit_price = locale.parse_money(text_of(unit_price.select_one(selectors.PRICE_TEXT)))
        unit = UNIT.search(text_of(unit_price.parent) or "") if unit_price.parent else None
        offer.unit = unit.group("unit") if unit else None


def _shipping(tag: Tag, locale: ProductsLocale, currency: str) -> Money | None:
    """The cost of the delivery, zero (in ``currency``, that of the price) if it is free."""
    price = attr_of(tag.select_one(selectors.OFFER_DELIVERY_PRICE), "data-csa-c-delivery-price")
    if locale.is_free(price):
        return Money(Decimal(0), currency)
    return locale.parse_money(price)


def _read_seller(offer: Offer, tag: Tag, locale: ProductsLocale) -> None:
    offer.seller_name = text_of(tag.select_one(selectors.OFFER_SOLD_BY))
    link = attr_of(tag.select_one(selectors.OFFER_SELLER_LINK), "href")
    offer.seller_id = parse_qs(urlsplit(link).query).get("seller", [None])[0] if link else None
    offer.seller_rating = locale.parse_rating(text_of(tag.select_one(selectors.OFFER_SELLER_RATING)))
    count = text_of(tag.select_one(selectors.OFFER_SELLER_RATING_COUNT))
    offer.seller_rating_count = locale.parse_rating_count(count)
    positive = locale.parse_positive(count)
    if positive is not None:
        offer.seller_positive_percent, offer.seller_positive_period = positive
