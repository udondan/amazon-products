"""The profile of a seller (``/sp?seller=ID``)."""

import copy
import re

from bs4 import BeautifulSoup, Tag

from amazon_products.exceptions import PageStructureError
from amazon_products.locales.base import ProductsLocale
from amazon_products.models import Seller, SellerFeedback, SellerRating
from amazon_products.parse import selectors
from amazon_products.parse.util import attr_of, check_page, spoken_text_of, text_of

#: The stars of a row of the rating histogram, in its id, e.g. ``star5``.
HISTOGRAM_STARS = re.compile(r"star(?P<stars>[1-5])")


def parse_seller_page(soup: BeautifulSoup, url: str, seller_id: str, locale: ProductsLocale) -> Seller:
    """Parse the profile of a seller.

    :raises PageStructureError: If the page has no seller name.
    """
    check_page(soup, url)
    name = text_of(soup.select_one(selectors.SELLER_NAME))
    if name is None:
        raise PageStructureError("The page has no seller name", url, selectors.SELLER_NAME)
    seller = Seller(id=seller_id, url=url, name=name, ratings=_ratings(soup, locale))
    summary = text_of(soup.select_one(selectors.SELLER_SUMMARY))
    seller.rating = next((rating.rating for rating in seller.ratings if rating.period == "12 months"), None)
    seller.rating_count = locale.parse_rating_count(summary)
    positive = locale.parse_positive(summary)
    seller.positive_percent = positive[0] if positive else None
    for row in soup.select(selectors.SELLER_HISTOGRAM_ROW):
        stars = HISTOGRAM_STARS.fullmatch(attr_of(row, "id") or "")
        share = locale.parse_int(attr_of(row.select_one(selectors.SELLER_HISTOGRAM_SHARE), "aria-valuenow"))
        if stars and share is not None:
            seller.rating_histogram[int(stars.group("stars"))] = share
    seller.customer_service_phone = text_of(soup.select_one(selectors.SELLER_PHONE))
    _read_business(seller, soup)
    seller.feedback = [_feedback(row, locale) for row in soup.select(selectors.SELLER_FEEDBACK)]
    return seller


def _ratings(soup: BeautifulSoup, locale: ProductsLocale) -> list[SellerRating]:
    ratings = []
    for period, selector in selectors.SELLER_RATINGS.items():
        if (tag := soup.select_one(selector)) is not None:
            ratings.append(
                SellerRating(
                    period=period,
                    rating=locale.parse_stars(text_of(tag.select_one(selectors.SELLER_RATING_STARS))),
                    count=locale.parse_rating_count(text_of(tag.select_one(selectors.SELLER_RATING_COUNT))),
                )
            )
    return ratings


def _read_business(seller: Seller, soup: BeautifulSoup) -> None:
    """The legal information: rows of a name and a value, and the lines of the address after them."""
    for row in soup.select(selectors.SELLER_DETAILS):
        if selectors.SELLER_DETAIL_ADDRESS_CLASS in (row.get("class") or []):
            if line := text_of(row):
                seller.business_address.append(line)
            continue
        row = copy.copy(row)  # the name is taken out of the row, which must not change the caller's page
        name_tag = row.select_one(selectors.SELLER_DETAIL_NAME)
        name = text_of(name_tag)
        if name_tag is None or name is None:
            continue
        name_tag.extract()
        if value := text_of(row):
            seller.business_details[name.rstrip(":").strip()] = value


def _feedback(row: Tag, locale: ProductsLocale) -> SellerFeedback:
    rating = locale.parse_rating(text_of(row.select_one(selectors.SELLER_FEEDBACK_RATING)))
    author, date = locale.parse_feedback_byline(text_of(row.select_one(selectors.SELLER_FEEDBACK_AUTHOR)))
    return SellerFeedback(
        rating=int(rating) if rating is not None else None,
        text=_full_text(row.select_one(selectors.SELLER_FEEDBACK_TEXT)),
        author=author,
        date=date,
        amazon_message=text_of(row.select_one(selectors.SELLER_FEEDBACK_AMAZON_MESSAGE)),
        response=_full_text(row.select_one(selectors.SELLER_FEEDBACK_RESPONSE)),
    )


def _full_text(tag: Tag | None) -> str | None:
    """The text of ``tag``, the full one of a long text that also has a shortened copy."""
    if tag is None:
        return None
    return text_of(tag.select_one(selectors.EXPANDED_TEXT)) or spoken_text_of(tag, without_links=True)
