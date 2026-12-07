import datetime
import json
from decimal import Decimal

import pytest
from bs4 import BeautifulSoup

from amazon_products.exceptions import CaptchaError, PageStructureError, SessionExpiredError
from amazon_products.locales.base import ProductsLocale
from amazon_products.models import ReviewsPaging
from amazon_products.parse.reviews import parse_reviews_page, parse_reviews_stream
from tests.conftest import (
    CAPTCHA_PAGE,
    DE_REVIEWS,
    DE_REVIEWS_FILTERED,
    DE_REVIEWS_NONE,
    DE_REVIEWS_PAGE_2,
    HTML_PARSER,
    read_fixture,
    soup_of,
)

URL = "https://www.amazon.de/product-reviews/B0DXDTX47W"
LIST = "<div id='cm_cr-review_list'></div>"


def page_of(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, HTML_PARSER)


def stream_of(*commands: list[str]) -> str:
    return "\n&&&\n".join(json.dumps(command) for command in commands)


def test_reviews_page(de: ProductsLocale) -> None:
    page = parse_reviews_page(soup_of(DE_REVIEWS), URL, de)
    assert page.url == URL
    assert page.title is not None
    assert page.title.startswith("Anker 240 W USB C to USB C Cable")
    assert (page.rating, page.rating_count, page.review_count) == (Decimal("4.8"), 8886, 3036)
    assert page.rating_histogram == {5: 90, 4: 7, 3: 2, 2: 0, 1: 1}
    assert page.paging == ReviewsPaging("page-2-token", "2", "cm_cr_arp_d_paging_btm_2")
    assert (page.csrf_token, page.ajax_path) == ("csrf-token", "/portal/customer-reviews/ajax/reviews/get/")
    assert len(page.reviews) == 10
    review = page.reviews[0]
    assert (review.id, review.rating, review.title) == ("R1UWACG993CH8K", 5, "Robustes Kabel, lädt schnell")
    assert (review.author, review.date, review.country) == ("Reviewer 1", datetime.date(2026, 11, 17), "Germany")
    assert (review.verified_purchase, review.helpful_count) == (True, 5)
    assert review.variant == "Size Name: 1,8m+1,8m Colour Name: BlackS."
    assert review.text is not None
    assert review.text.startswith("Das Kabel macht einen sehr hochwertigen Eindruck.")
    with_images = {review.id: review.images for review in page.reviews if review.images}
    assert list(with_images) == ["R3KZJ3GHQ6H7X8", "R1O18DSDLGE30G"]
    assert with_images["R3KZJ3GHQ6H7X8"] == ["https://m.media-amazon.com/images/I/81s1G2LzmtL.jpg"]
    assert all(review.title and "out of 5 stars" not in review.title for review in page.reviews)


def test_reviews_page_filtered(de: ProductsLocale) -> None:
    page = parse_reviews_page(soup_of(DE_REVIEWS_FILTERED), URL, de)
    assert (page.review_count, page.rating_count, len(page.reviews)) == (256, 8886, 10)
    assert {review.rating for review in page.reviews} <= {1, 2, 3}
    assert all(review.verified_purchase for review in page.reviews)
    assert page.paging is not None


def test_reviews_page_none(de: ProductsLocale) -> None:
    page = parse_reviews_page(soup_of(DE_REVIEWS_NONE), URL, de)
    assert (page.review_count, page.reviews, page.paging) == (0, [], None)
    assert page.rating == Decimal("4.8")


def test_reviews_page_without_list(de: ProductsLocale) -> None:
    with pytest.raises(PageStructureError, match="no list of reviews") as error:
        parse_reviews_page(page_of("<p>Something else</p>"), URL, de)
    assert error.value.selector == "#cm_cr-review_list"


def test_reviews_page_sign_in(de: ProductsLocale) -> None:
    html = "<form name='signIn'><input type='email' name='email'></form>"
    with pytest.raises(SessionExpiredError):
        parse_reviews_page(page_of(html), URL, de)


@pytest.mark.parametrize(
    "state",
    ["no json", "[]", ""],
)
def test_reviews_page_without_settings(de: ProductsLocale, state: str) -> None:
    html = f"{LIST}<span id='cr-state-object' data-state='{state}'></span>"
    page = parse_reviews_page(page_of(html), URL, de)
    assert (page.csrf_token, page.ajax_path, page.reviews, page.title) == (None, None, [], None)


@pytest.mark.parametrize(
    "button",
    [
        "<a data-hook='show-more-button' data-reftag='r' data-reviews-state-param='no json'>More</a>",
        "<a data-hook='show-more-button' data-reftag='r' data-reviews-state-param='[1]'>More</a>",
        """<a data-hook='show-more-button' data-reftag='r' data-reviews-state-param='{"pageNumber":"2"}'>More</a>""",
        """<a data-hook='show-more-button' data-reviews-state-param='{"pageNumber":"2","nextPageToken":"T"}'>M</a>""",
    ],
)
def test_reviews_page_unreadable_button(de: ProductsLocale, button: str) -> None:
    with pytest.raises(PageStructureError, match="button to the next page") as error:
        parse_reviews_page(page_of(LIST + button), URL, de)
    assert error.value.selector == "[data-hook='show-more-button']"


def test_reviews_stream(de: ProductsLocale) -> None:
    page = parse_reviews_stream(read_fixture(DE_REVIEWS_PAGE_2), URL, de)
    assert page.url == URL
    assert len(page.reviews) == 10
    assert page.reviews[0].id == "R1KKHJIVK6YILZ"
    assert page.paging == ReviewsPaging("page-3-token", "3", "cm_cr_getr_d_paging_btm_3")
    assert (page.title, page.review_count, page.csrf_token) == (None, None, None)


def test_reviews_stream_last_page(de: ProductsLocale) -> None:
    review = "<li data-hook='review' id='R1'><span data-hook='review-title'>Last</span></li>"
    review += "<li data-hook='review' id='R2'><span>No title</span></li>"
    text = stream_of(
        ["script", "ue()"],
        ["update", "#cm_cr-pagination_bar", ""],
        ["append", "#cm_cr-review_list", review],
        ["update", "#cm_cr-pagination_bar", "<span>No more reviews</span>"],
        ["loaded"],
    )
    page = parse_reviews_stream(text + "\n&&&\n", URL, de)
    assert [(review.id, review.title) for review in page.reviews] == [("R1", "Last"), ("R2", None)]
    assert page.paging is None


def test_reviews_stream_not_json(de: ProductsLocale) -> None:
    with pytest.raises(PageStructureError, match="no stream of updates"):
        parse_reviews_stream("<html>Not a stream</html>", URL, de)


@pytest.mark.parametrize(
    ("html", "error"),
    [
        (CAPTCHA_PAGE, CaptchaError),
        ("<form name='signIn'><input type='email' name='email'></form>", SessionExpiredError),
    ],
)
def test_reviews_stream_error_page(de: ProductsLocale, html: str, error: type[Exception]) -> None:
    with pytest.raises(error):
        parse_reviews_stream(html, URL, de)


def test_reviews_stream_without_reviews(de: ProductsLocale) -> None:
    with pytest.raises(PageStructureError, match="no reviews to append") as error:
        parse_reviews_stream(stream_of(["update", "#cm_cr-pagination_bar", ""], ["loaded"]), URL, de)
    assert error.value.selector == "#cm_cr-review_list"
