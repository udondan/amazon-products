import datetime
import json
from decimal import Decimal
from typing import Any

import pytest
from bs4 import BeautifulSoup

from amazon_products.exceptions import CaptchaError, PageStructureError, SessionExpiredError
from amazon_products.locales.base import ProductsLocale
from amazon_products.parse.review_data import parse_reviews_data
from amazon_products.parse.reviews import parse_reviews_page
from tests.conftest import (
    CAPTCHA_PAGE,
    ES_REVIEWS,
    ES_REVIEWS_FILTERED,
    ES_REVIEWS_PAGE_2,
    HTML_PARSER,
    read_fixture,
    soup_of,
)

URL = "https://www.amazon.es/product-reviews/B08M49JGKB"
NEXT_PATH = "/portal/customer-reviews/ajax/reviews/get/?asin=B08M49JGKB&deviceType=desktop&pageNumber={number}"


def page_of(data: str, host: str = "{}") -> BeautifulSoup:
    html = f"<script id='arp-bootstrap'>{data}</script><script id='arp-host-bootstrap'>{host}</script>"
    return BeautifulSoup(html, HTML_PARSER)


def data_of(*reviews: Any, **parts: Any) -> str:
    return json.dumps({"reviewList": {"reviews": reviews}, **parts})


def test_data_page(es: ProductsLocale) -> None:
    page = parse_reviews_page(soup_of(ES_REVIEWS), URL, es)
    assert page.url == URL
    assert page.title == (
        "PNY CS1030 1TB M.2 NVMe PCIe Gen3 x4, Read Speed 2100MB/s, Write Speed 1700MB/s "
        "Internal Solid State Drive (SSD)"
    )
    assert (page.rating, page.rating_count, page.review_count) == (Decimal("4.6"), 2426, 506)
    assert page.rating_histogram == {5: 83, 4: 9, 3: 4, 2: 1, 1: 3}
    assert (page.csrf_token, page.ajax_path, page.paging) == ("csrf-token", None, None)
    assert page.next_path is not None
    assert page.next_path.startswith(NEXT_PATH.format(number=2) + "&nextPageToken=page-2-token")
    assert len(page.reviews) == 10
    review = page.reviews[0]
    assert (review.id, review.rating, review.title) == ("R968WW8OAJ1ZH", 5, "Buena calidad/precio")
    assert (review.author, review.date, review.country) == ("Reviewer 1", datetime.date(2026, 11, 2), "Spain")
    assert (review.verified_purchase, review.variant) == (True, "Capacity: 250GB")
    assert review.text == (
        "Buen disco y con una muy buena relación calidad/precio dentro del contexto de locura de precios de los SSD. "
        "Lo he comprado para un Mac Mini que es muy exquisito con los NVMe y no me reconocía los NVMe chinacos que "
        "tengo. Funciona muy bien y con unas temperaturas muy correctas."
    )
    assert [review.helpful_count for review in page.reviews] == [0, 0, 0, 0, 1, 0, 0, 1, 1, 0]


def test_data_page_filtered(es: ProductsLocale) -> None:
    page = parse_reviews_page(soup_of(ES_REVIEWS_FILTERED), URL, es)
    assert (page.review_count, page.rating_count, len(page.reviews)) == (78, 2426, 10)
    assert {review.rating for review in page.reviews} == {1, 2, 3}
    assert {review.country for review in page.reviews} >= {"Spain", "France", "the United States"}
    with_images = {review.id: review.images for review in page.reviews if review.images}
    assert list(with_images) == ["RRWILMD0WNJ8G"]
    assert with_images["RRWILMD0WNJ8G"][0] == "https://m.media-amazon.com/images/I/6193JC423EL.jpg"


def test_data_later_page(es: ProductsLocale) -> None:
    page = parse_reviews_data(read_fixture(ES_REVIEWS_PAGE_2), URL, es)
    assert (page.url, len(page.reviews), page.reviews[0].id) == (URL, 10, "R1NEJHO3MU1FCH")
    assert page.next_path is not None
    assert page.next_path.startswith(NEXT_PATH.format(number=3) + "&nextPageToken=page-3-token")


def test_data_page_with_little_data(es: ProductsLocale) -> None:
    """What the data do not have is missing, and a review without an ID is left out."""
    ratings = {"summaryAvailable": False, "rating": 0, "ratingCount": 0, "histogram": []}
    page = parse_reviews_page(page_of(data_of({"id": "R1"}, {"title": "No ID"}, None, ratings=ratings)), URL, es)
    assert (page.title, page.rating, page.rating_count, page.review_count) == (None, None, None, None)
    assert (page.rating_histogram, page.csrf_token, page.next_path) == ({}, None, None)
    assert [review.id for review in page.reviews] == ["R1"]
    review = page.reviews[0]
    assert (review.rating, review.title, review.text, review.date) == (None, None, None, None)
    assert (review.verified_purchase, review.helpful_count, review.images) == (False, 0, [])


@pytest.mark.parametrize("data", ["no json", "[]", "", "{}", '{"reviewList": {"reviews": null}}'])
def test_data_page_without_list(es: ProductsLocale, data: str) -> None:
    with pytest.raises(PageStructureError, match="no list of reviews") as error:
        parse_reviews_page(page_of(data), URL, es)
    assert error.value.selector == "script#arp-bootstrap"


def test_data_page_without_host(es: ProductsLocale) -> None:
    soup = BeautifulSoup(f"<script id='arp-bootstrap'>{data_of()}</script>", HTML_PARSER)
    page = parse_reviews_page(soup, URL, es)
    assert (page.reviews, page.csrf_token) == ([], None)


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("<html>No JSON</html>", PageStructureError),
        ("[]", PageStructureError),
        (CAPTCHA_PAGE, CaptchaError),
        ("<form name='signIn'><input type='email' name='email'></form>", SessionExpiredError),
    ],
)
def test_data_later_page_unreadable(es: ProductsLocale, text: str, error: type[Exception]) -> None:
    with pytest.raises(error):
        parse_reviews_data(text, URL, es)
