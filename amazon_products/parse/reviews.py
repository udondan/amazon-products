"""Customer reviews: those of a product page, and the page of all reviews of a product with its later pages."""

import copy
import json
import logging
from typing import Any

from bs4 import BeautifulSoup, Tag

from amazon_products.exceptions import PageStructureError
from amazon_products.locales.base import ProductsLocale
from amazon_products.models import ProductReview, ReviewsPage, ReviewsPaging
from amazon_products.parse import selectors
from amazon_products.parse.review_data import parse_reviews_data_page
from amazon_products.parse.util import attr_of, check_page, full_size_images, spoken_text_of, text_of

#: The parser of the HTML in a stream of updates
HTML_PARSER = "html.parser"

logger = logging.getLogger(__name__)

#: The separator of the updates of a later page of reviews, each a JSON array such as ``["append", target, html]``.
STREAM_SEPARATOR = "&&&"


def parse_reviews(tag: Tag, locale: ProductsLocale) -> list[ProductReview]:
    """The reviews within ``tag``, each once."""
    reviews: list[ProductReview] = []
    for review in tag.select(selectors.PRODUCT_REVIEW):
        review_id = attr_of(review, "id")
        if review_id is None or any(known.id == review_id for known in reviews):
            continue
        reviews.append(_review(review, review_id, locale))
    return reviews


def _review(tag: Tag, review_id: str, locale: ProductsLocale) -> ProductReview:
    rating = locale.parse_rating(text_of(tag.select_one(selectors.PRODUCT_REVIEW_RATING)))
    country, date = locale.parse_review_date(text_of(tag.select_one(selectors.PRODUCT_REVIEW_DATE)))
    return ProductReview(
        id=review_id,
        rating=int(rating) if rating is not None else None,
        title=_title(tag),
        author=text_of(tag.select_one(selectors.PRODUCT_REVIEW_AUTHOR)),
        date=date,
        country=country,
        variant=text_of(tag.select_one(selectors.PRODUCT_REVIEW_VARIANT)),
        verified_purchase=tag.select_one(selectors.PRODUCT_REVIEW_VERIFIED) is not None,
        text=spoken_text_of(tag.select_one(selectors.PRODUCT_REVIEW_TEXT)),
        helpful_count=locale.parse_helpful_count(text_of(tag.select_one(selectors.PRODUCT_REVIEW_HELPFUL))),
        images=full_size_images(attr_of(image, "src") for image in tag.select(selectors.PRODUCT_REVIEW_IMAGE)),
    )


def _title(review: Tag) -> str | None:
    """The title of a review, without the stars that the page of all reviews shows in it."""
    title = review.select_one(selectors.PRODUCT_REVIEW_TITLE)
    if title is None:
        return None
    title = copy.copy(title)
    for stars in title.select(selectors.PRODUCT_REVIEW_TITLE_STARS):
        stars.decompose()
    return spoken_text_of(title)


def parse_histogram(soup: BeautifulSoup, locale: ProductsLocale) -> dict[int, int]:
    """The share of the ratings in percent by stars."""
    histogram: dict[int, int] = {}
    for row in soup.select(selectors.PRODUCT_HISTOGRAM_ROW):
        label = row.select_one(selectors.PRODUCT_HISTOGRAM_LABEL)
        share = locale.parse_histogram_row(attr_of(label, "aria-label") or text_of(label))
        if share is not None:
            histogram.setdefault(*share)
    return histogram


def parse_reviews_page(soup: BeautifulSoup, url: str, locale: ProductsLocale) -> ReviewsPage:
    """Parse the first page of all reviews of a product (``/product-reviews/ASIN``), with the reviews as HTML or JSON.

    :raises PageStructureError: If the page has no list of reviews, or its button to the next page cannot be read.
    """
    check_page(soup, url)
    if soup.select_one(selectors.REVIEWS_DATA) is not None:
        return parse_reviews_data_page(soup, url, locale)
    reviews = soup.select_one(selectors.REVIEWS_LIST)
    if reviews is None:
        raise PageStructureError("The page has no list of reviews", url, selectors.REVIEWS_LIST)
    state = _state(soup)
    return ReviewsPage(
        url=url,
        reviews=parse_reviews(reviews, locale),
        paging=_paging(soup, url),
        title=text_of(soup.select_one(selectors.REVIEWS_PRODUCT_LINK)),
        rating=locale.parse_rating(text_of(soup.select_one(selectors.REVIEWS_RATING))),
        rating_count=locale.parse_rating_count(text_of(soup.select_one(selectors.REVIEWS_RATING_COUNT))),
        review_count=locale.parse_review_count(text_of(soup.select_one(selectors.REVIEWS_COUNT))),
        rating_histogram=parse_histogram(soup, locale),
        csrf_token=_string(state.get("reviewsCsrfToken")),
        ajax_path=_string(state.get("reviewsAjaxUrl")),
    )


def parse_reviews_stream(text: str, url: str, locale: ProductsLocale) -> ReviewsPage:
    """Parse a later page of reviews: the updates of the first page, which the button to the next page posts for.

    :raises PageStructureError: If the response is no stream of updates, has no reviews to append, or its button to
        the next page cannot be read.
    """
    page = ReviewsPage(url=url, reviews=[])
    appended = False
    for command in _commands(text, url):
        action, target, html = command
        if action == "append" and target == selectors.REVIEWS_STREAM_LIST:
            page.reviews.extend(parse_reviews(BeautifulSoup(html, HTML_PARSER), locale))
            appended = True
        elif target == selectors.REVIEWS_STREAM_PAGING:
            # The bar is emptied first, then filled with the button to the page after this one, if there is one
            page.paging = _paging(BeautifulSoup(html, HTML_PARSER), url)
    if not appended:
        raise PageStructureError("The page has no reviews to append", url, selectors.REVIEWS_STREAM_LIST)
    return page


def _commands(text: str, url: str) -> list[tuple[str, str, str]]:
    """The updates of a stream that carry HTML, e.g. ``("append", "#cm_cr-review_list", "<li …>")``."""
    commands = []
    for chunk in text.split(STREAM_SEPARATOR):
        if not chunk.strip():
            continue
        try:
            command = json.loads(chunk)
        except ValueError as e:
            # Amazon answers with a page instead, e.g. with a captcha or to sign in
            check_page(BeautifulSoup(text, HTML_PARSER), url)
            raise PageStructureError("The page is no stream of updates", url) from e
        if isinstance(command, list) and len(command) >= 3 and all(isinstance(part, str) for part in command[:3]):
            commands.append((command[0], command[1], command[2]))
    return commands


def _state(soup: BeautifulSoup) -> dict[str, Any]:
    """The settings of the page, empty if it has none."""
    try:
        state = json.loads(attr_of(soup.select_one(selectors.REVIEWS_STATE), "data-state") or "{}")
    except ValueError:
        logger.warning("The settings of the page of reviews are no JSON, so the next pages cannot be loaded.")
        return {}
    return state if isinstance(state, dict) else {}


def _paging(soup: BeautifulSoup, url: str) -> ReviewsPaging | None:
    """What the next page is requested with, ``None`` if there is no button to it.

    :raises PageStructureError: If the button cannot be read.
    """
    button = soup.select_one(selectors.REVIEWS_SHOW_MORE)
    if button is None:
        return None
    try:
        state = json.loads(attr_of(button, "data-reviews-state-param") or "{}")
    except ValueError:
        state = None
    if not isinstance(state, dict):
        state = {}
    token, number = _string(state.get("nextPageToken")), _string(state.get("pageNumber"))
    reftag = attr_of(button, "data-reftag")
    if token is None or number is None or reftag is None:
        raise PageStructureError(
            "The button to the next page of reviews cannot be read", url, selectors.REVIEWS_SHOW_MORE
        )
    return ReviewsPaging(next_page_token=token, page_number=number, reftag=reftag)


def _string(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None
