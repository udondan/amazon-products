"""The page of all reviews of a product that builds its reviews from JSON, and its later pages.

Amazon serves it instead of the page with the reviews as HTML (see :mod:`amazon_products.parse.reviews`), so far on
amazon.es.
"""

import json
from decimal import Decimal
from typing import Any

from bs4 import BeautifulSoup

from amazon_products.exceptions import PageStructureError
from amazon_products.locales.base import ProductsLocale, normalize_space
from amazon_products.models import ProductReview, ReviewsPage
from amazon_products.parse import selectors
from amazon_products.parse.util import check_page, full_size_images

#: The parser of a page that Amazon answers with instead of JSON
HTML_PARSER = "html.parser"


def parse_reviews_data_page(soup: BeautifulSoup, url: str, locale: ProductsLocale) -> ReviewsPage:
    """Parse the first page of all reviews, which holds its data in two scripts.

    :raises PageStructureError: If the data are no JSON or have no list of reviews.
    """
    return _page(
        script_data(soup, selectors.REVIEWS_DATA), script_data(soup, selectors.REVIEWS_HOST_DATA), url, locale
    )


def parse_reviews_data(text: str, url: str, locale: ProductsLocale) -> ReviewsPage:
    """Parse a later page of reviews: JSON with the data of both scripts of the first page.

    :raises PageStructureError: If the response is no JSON or has no list of reviews.
    """
    try:
        data = _dict(json.loads(text))
    except ValueError as e:
        # Amazon answers with a page instead, e.g. with a captcha or to sign in
        check_page(BeautifulSoup(text, HTML_PARSER), url)
        raise PageStructureError("The page of reviews is no JSON", url) from e
    return _page(_dict(data.get("payload")), _dict(data.get("host")), url, locale)


def _page(data: dict[str, Any], host: dict[str, Any], url: str, locale: ProductsLocale) -> ReviewsPage:
    review_list = _dict(data.get("reviewList"))
    reviews = review_list.get("reviews")
    if not isinstance(reviews, list):
        raise PageStructureError("The data of the page have no list of reviews", url, selectors.REVIEWS_DATA)
    ratings = _dict(data.get("ratings"))
    if not ratings.get("summaryAvailable"):
        ratings = {}
    rating = ratings.get("rating")
    return ReviewsPage(
        url=url,
        reviews=[_review(review, locale) for review in map(_dict, reviews) if _text(review.get("id"))],
        title=_text(_dict(data.get("product")).get("productTitle")),
        rating=Decimal(str(rating)) if rating else None,
        rating_count=ratings.get("ratingCount"),
        review_count=locale.parse_review_count(_text(review_list.get("reviewCountText"))),
        # The shares of the ratings in percent, from 1 star to 5 stars
        rating_histogram=dict(enumerate(ratings.get("histogram") or [], 1)),
        csrf_token=_text(host.get("csrfToken")),
        next_path=_text(_dict(data.get("pagination")).get("nextAjaxUrl")),
    )


def _review(review: dict[str, Any], locale: ProductsLocale) -> ProductReview:
    rating = review.get("rating")
    country, date = locale.parse_review_date(_text(review.get("dateText")))
    return ProductReview(
        id=review["id"],
        rating=int(rating) if rating else None,
        title=_text(review.get("title")),
        author=_text(review.get("authorDisplayName")),
        date=date,
        country=country,
        variant=_text(review.get("variationText")),
        verified_purchase=bool(review.get("verifiedPurchase")),
        text=_text(review.get("body")),
        helpful_count=review.get("helpfulCount") or 0,
        images=full_size_images(_text(_dict(image).get("imageUrl")) for image in review.get("images") or []),
    )


def script_data(soup: BeautifulSoup, selector: str) -> dict[str, Any]:
    """The data of a script of the page, empty if the page does not have it or it is no JSON."""
    script = soup.select_one(selector)
    try:
        return _dict(json.loads(script.string or "")) if script is not None else {}
    except ValueError:
        return {}


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _text(value: Any) -> str | None:
    """The normalized text of a value, ``None`` if it is no text or empty."""
    return normalize_space(value) or None if isinstance(value, str) else None
