import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
import responses

from amazon_products.client import ProductsClient
from amazon_products.exceptions import CaptchaError, FilterError, NotFoundError, ProductsError, SessionExpiredError
from amazon_products.models import (
    Category,
    OfferFilter,
    ReviewFilters,
    ReviewSort,
    ReviewStars,
    SearchQuery,
)
from tests.conftest import (
    CAPTCHA_PAGE,
    COM_BASE_URL,
    COM_OFFERS,
    COM_OFFERS_ASIN,
    COM_OFFERS_FILTERED,
    COM_OFFERS_NONE,
    COM_OFFERS_PAGE_2,
    DE_ANKER,
    DE_BASE_URL,
    DE_FOUR_STARS,
    DE_OFFERS,
    DE_PRIME,
    DE_PRODUCT,
    DE_PRODUCT_ASIN,
    DE_REVIEWS,
    DE_REVIEWS_AJAX_URL,
    DE_REVIEWS_NONE,
    DE_REVIEWS_PAGE_2,
    DE_REVIEWS_URL,
    DE_SEARCH,
    DE_SEARCH_FILTERED,
    DE_SEARCH_PAGE_2,
    DE_SEARCH_URL,
    DE_SELLER,
    DE_SELLER_ID,
    ES_BASE_URL,
    ES_DOMAIN,
    ES_REVIEWS,
    ES_REVIEWS_ASIN,
    ES_REVIEWS_DATA_URL,
    ES_REVIEWS_PAGE_2,
    ES_REVIEWS_URL,
    TEXT_HTML_UTF8,
    html_response,
    make_session,
    read_fixture,
    request_urls,
)

BROKEN_PAGE = "<html><body><p>No results area</p></body></html>"


@pytest.fixture
def client(tmp_path: Path) -> ProductsClient:
    return ProductsClient(make_session(tmp_path), delay=0, retry_delay=0)


@pytest.fixture
def es_client(tmp_path: Path) -> ProductsClient:
    return ProductsClient(make_session(tmp_path, domain=ES_DOMAIN), delay=0, retry_delay=0)


def params(url: str) -> dict[str, list[str]]:
    return parse_qs(urlparse(url).query)


def broken_response(mock: responses.RequestsMock) -> None:
    mock.get(DE_SEARCH_URL, body=BROKEN_PAGE, content_type=TEXT_HTML_UTF8)


def test_search(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    html_response(mock, DE_SEARCH_URL, DE_SEARCH_PAGE_2)
    result = client.search(SearchQuery("usb c kabel"), pages=2)
    assert (len(result.items), result.pages, result.parse_errors) == (44, 2, [])
    assert (result.total_results, result.total_results_more) == (20000, True)
    assert result.url == request_urls(mock)[0]
    assert [params(url) for url in request_urls(mock)] == [
        {"k": ["usb c kabel"]},
        {"k": ["usb c kabel"], "page": ["2"]},
    ]
    assert {group.key for group in result.filters} >= {"p_85", "p_72", "p_123"}


def test_search_max_results(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    result = client.search(SearchQuery("usb c kabel"), pages=5, max_results=5)
    assert (len(result.items), result.pages) == (5, 1)
    assert len(mock.calls) == 1


def test_search_exclude_sponsored(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    result = client.search(SearchQuery("usb c kabel"), exclude_sponsored=True)
    assert result.items
    assert not [item for item in result.items if item.sponsored]
    assert len(result.items) < 22


def test_search_last_page(client: ProductsClient, mock: responses.RequestsMock) -> None:
    """The search ends with the last page, even if more pages are allowed."""
    last_page = read_fixture(DE_SEARCH).replace("s-pagination-next", "s-pagination-disabled")
    mock.get(DE_SEARCH_URL, body=last_page.encode(), content_type=TEXT_HTML_UTF8)
    result = client.search(SearchQuery("usb c kabel"), pages=3)
    assert (len(result.items), result.pages) == (22, 1)
    assert len(mock.calls) == 1


def test_search_named_filters(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    result = client.search(SearchQuery("usb c kabel", prime=True, min_rating=4, brands=["Anker"]))
    urls = request_urls(mock)
    # The first page resolves the filters, the second is the filtered search
    assert len(urls) == 2
    assert params(urls[0]) == {"k": ["usb c kabel"]}
    assert params(urls[1])["rh"] == [f"{DE_PRIME},{DE_FOUR_STARS},{DE_ANKER}"]
    assert result.url == urls[1]


def test_search_named_filters_in_rounds(client: ProductsClient, mock: responses.RequestsMock) -> None:
    """A department's filters show up only once the search is in the department."""
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    html_response(mock, DE_SEARCH_URL, DE_SEARCH_FILTERED)
    query = SearchQuery("usb c kabel", brands=["Anker"], filters=[("Department", "Barebone PCs")])
    client.search(query)
    urls = request_urls(mock)
    assert len(urls) == 3
    assert params(urls[1])["rh"] == [DE_ANKER]
    assert params(urls[2])["rh"] == [f"{DE_ANKER},n:430160031"]


def test_search_brand_fallback(
    client: ProductsClient, mock: responses.RequestsMock, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    client.search(SearchQuery("usb c kabel", brands=["Delock"]))
    assert params(request_urls(mock)[1])["rh"] == ["p_89:Delock"]
    assert "does not list --brand Delock, filtering by p_89:Delock instead" in caplog.text


def test_search_brand_fallback_keeps_alternatives(client: ProductsClient, mock: responses.RequestsMock) -> None:
    """A listed and an unlisted brand both go by name, so either of them matches."""
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    client.search(SearchQuery("usb c kabel", prime=True, brands=["Anker", "Delock"]))
    assert params(request_urls(mock)[-1])["rh"] == [f"{DE_PRIME},p_89:Anker|Delock"]


def test_search_unresolved_filter(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    with pytest.raises(FilterError, match="The results page offers no filter for --filter Color=Red"):
        client.search(SearchQuery("usb c kabel", filters=[("Color", "Red")]))
    assert len(mock.calls) == 1


def test_search_first_page_fails(client: ProductsClient, mock: responses.RequestsMock, failed_dir: Path) -> None:
    broken_response(mock)
    with pytest.raises(ProductsError) as error:
        client.search(SearchQuery("usb c kabel"))
    saved = next(path for path in failed_dir.iterdir() if path.name.endswith("_search_1_2.html"))
    assert str(error.value) == (
        f"The page has no search results area (page: {request_urls(mock)[0]}, page saved to {saved})"
    )


def test_search_first_page_not_saved(tmp_path: Path, mock: responses.RequestsMock) -> None:
    mock.get(DE_SEARCH_URL, body="<p>error</p>", status=500, content_type=TEXT_HTML_UTF8)
    client = ProductsClient(make_session(tmp_path), delay=0, retry_delay=0)
    with pytest.raises(ProductsError) as error:
        client.search(SearchQuery("usb c kabel"))
    assert "page saved to" not in str(error.value)


def test_search_later_page_fails(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    broken_response(mock)
    result = client.search(SearchQuery("usb c kabel"), pages=3)
    # The search stops at the page that could not be read
    assert (len(result.items), result.pages) == (22, 1)
    assert len(result.parse_errors) == 1
    assert result.parse_errors[0].url == request_urls(mock)[1]
    assert result.parse_errors[0].html_path is not None


def test_search_later_page_missing(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    mock.get(DE_SEARCH_URL, body="<h1>Not found</h1>", status=404, content_type=TEXT_HTML_UTF8)
    result = client.search(SearchQuery("usb c kabel"), pages=3)
    # Not retried, and the items of the first page are kept
    assert (len(result.items), result.pages, len(mock.calls)) == (22, 1, 2)
    error = result.parse_errors[0]
    assert (error.url, error.html_path) == (request_urls(mock)[1], None)
    assert "does not exist" in error.message


def test_search_no_pages(client: ProductsClient, mock: responses.RequestsMock) -> None:
    with pytest.raises(ProductsError, match="At least one results page must be loaded"):
        client.search(SearchQuery("usb c kabel"), pages=0)
    assert not mock.calls


def test_filters(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    filters = client.filters(SearchQuery("usb c kabel", category="computers"))
    assert params(filters.url) == {"k": ["usb c kabel"], "i": ["computers"]}
    assert len(filters.categories) == 52
    assert Category("computers", "Computers & Accessories") in filters.categories
    assert filters.sorts[0] == "relevanceblender"
    assert {group.key for group in filters.groups} >= {"p_85", "p_72", "p_123"}


def test_filters_fails(client: ProductsClient, mock: responses.RequestsMock) -> None:
    broken_response(mock)
    with pytest.raises(ProductsError, match="The page has no search results area"):
        client.filters(SearchQuery("usb c kabel"))


def test_product(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}", DE_PRODUCT)
    product = client.product(f" {DE_PRODUCT_ASIN.lower()} ")
    assert request_urls(mock) == [f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}"]
    assert (product.asin, product.brand) == (DE_PRODUCT_ASIN, "Anker")


def test_product_not_found(client: ProductsClient, mock: responses.RequestsMock) -> None:
    mock.get(f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}", body="<p>not found</p>", status=404, content_type=TEXT_HTML_UTF8)
    with pytest.raises(NotFoundError):
        client.product(DE_PRODUCT_ASIN)


def test_product_broken(client: ProductsClient, mock: responses.RequestsMock) -> None:
    mock.get(f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}", body=BROKEN_PAGE, content_type=TEXT_HTML_UTF8)
    with pytest.raises(ProductsError, match="The page has no product title"):
        client.product(DE_PRODUCT_ASIN)
    assert len(mock.calls) == 2


@pytest.mark.parametrize(
    "value",
    [
        DE_PRODUCT_ASIN,
        f"{DE_BASE_URL}/-/en/Anker-Cable/dp/{DE_PRODUCT_ASIN}/ref=sr_1_1?th=1",
        f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}",
        f"{DE_BASE_URL}/gp/product/{DE_PRODUCT_ASIN}?psc=1",
        f"http://www.amazon.de/gp/aw/d/{DE_PRODUCT_ASIN}",
    ],
)
def test_asin_of(client: ProductsClient, value: str) -> None:
    assert client.asin_of(value) == DE_PRODUCT_ASIN


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("B0DXDTX47", "is no ASIN or product URL"),
        ("ftp://www.amazon.de/dp/B0DXDTX47W", "is no ASIN or product URL"),
        ("https:///dp/B0DXDTX47W", "is no ASIN or product URL"),
        (f"https://www.amazon.com/dp/{DE_PRODUCT_ASIN}", "is not a page of https://www.amazon.de, the site of"),
        (f"{DE_BASE_URL}/s?k=kabel", "is no product URL"),
        (f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}X", "is no product URL"),
    ],
)
def test_asin_of_invalid(client: ProductsClient, value: str, message: str) -> None:
    with pytest.raises(ProductsError, match=message):
        client.asin_of(value)


def offers_url(base_url: str = DE_BASE_URL, asin: str = DE_PRODUCT_ASIN) -> re.Pattern[str]:
    return re.compile(re.escape(f"{base_url}/gp/product/ajax/aodAjaxMain?asin={asin}&pageno=") + r".*")


def test_offers(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, offers_url(), DE_OFFERS)
    offers = client.offers(f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}", pages=3)
    # The total of 3 is reached on the first page
    assert request_urls(mock) == [f"{DE_BASE_URL}/gp/product/ajax/aodAjaxMain?asin={DE_PRODUCT_ASIN}&pageno=1"]
    assert (offers.asin, offers.filters, offers.total_offers, offers.pages) == (DE_PRODUCT_ASIN, [], 3, 1)
    assert offers.url == request_urls(mock)[0]
    assert offers.title is not None
    assert len(offers.offers) == 4
    assert offers.offers[0].featured


def test_offers_unknown_total(client: ProductsClient, mock: responses.RequestsMock) -> None:
    """Without a stated total, the pages are loaded up to the limit."""
    html = read_fixture(DE_OFFERS).replace('<input id="aod-total-offer-count" type="hidden" value="3">', "")
    mock.add(responses.GET, offers_url(), body=html, content_type=TEXT_HTML_UTF8)
    offers = client.offers(DE_PRODUCT_ASIN, pages=2)
    assert [params(url)["pageno"] for url in request_urls(mock)] == [["1"], ["2"]]
    assert (offers.pages, offers.total_offers, len(offers.offers)) == (2, None, 8)


def test_offers_pages(tmp_path: Path, mock: responses.RequestsMock) -> None:
    client = ProductsClient(make_session(tmp_path, "amazon.com", logged_in=False), delay=0)
    url = offers_url(COM_BASE_URL, COM_OFFERS_ASIN)
    html_response(mock, url, COM_OFFERS)
    html_response(mock, url, COM_OFFERS_PAGE_2)
    offers = client.offers(COM_OFFERS_ASIN, pages=2)
    assert [params(url)["pageno"] for url in request_urls(mock)] == [["1"], ["2"]]
    assert (offers.pages, offers.total_offers, len(offers.offers)) == (2, 51, 21)
    assert offers.parse_errors == []


def test_offers_filters(tmp_path: Path, mock: responses.RequestsMock) -> None:
    """With filters, the featured offer is left out, and no page is loaded after the total is reached."""
    client = ProductsClient(make_session(tmp_path, "amazon.com", logged_in=False), delay=0)
    html_response(mock, offers_url(COM_BASE_URL, COM_OFFERS_ASIN), COM_OFFERS_FILTERED)
    filters = [OfferFilter.USED_LIKE_NEW, OfferFilter.PRIME, OfferFilter.USED_LIKE_NEW]
    offers = client.offers(COM_OFFERS_ASIN, filters=filters, pages=5)
    assert len(mock.calls) == 1
    assert params(request_urls(mock)[0])["filters"] == ['{"all":true,"usedLikeNew":true,"primeEligible":true}']
    assert offers.filters == [OfferFilter.USED_LIKE_NEW, OfferFilter.PRIME]
    assert (offers.total_offers, len(offers.offers)) == (8, 8)
    assert not any(offer.featured for offer in offers.offers)


def test_offers_none(tmp_path: Path, mock: responses.RequestsMock) -> None:
    client = ProductsClient(make_session(tmp_path, "amazon.com", logged_in=False), delay=0)
    html_response(mock, offers_url(COM_BASE_URL), COM_OFFERS_NONE)
    offers = client.offers(DE_PRODUCT_ASIN, pages=2)
    assert (len(mock.calls), offers.offers, offers.total_offers) == (1, [], 0)


def test_offers_later_page_fails(tmp_path: Path, mock: responses.RequestsMock) -> None:
    client = ProductsClient(make_session(tmp_path, "amazon.com", logged_in=False), delay=0)
    url = offers_url(COM_BASE_URL, COM_OFFERS_ASIN)
    html_response(mock, url, COM_OFFERS)
    mock.get(url, body=BROKEN_PAGE, content_type=TEXT_HTML_UTF8)
    offers = client.offers(COM_OFFERS_ASIN, pages=3)
    # The second page is tried twice, then the offers end
    assert len(mock.calls) == 3
    assert (offers.pages, len(offers.offers)) == (1, 11)
    assert [error.message for error in offers.parse_errors] == ["The page lists no offers"]


def test_offers_later_page_missing(tmp_path: Path, mock: responses.RequestsMock) -> None:
    client = ProductsClient(make_session(tmp_path, "amazon.com", logged_in=False), delay=0)
    url = offers_url(COM_BASE_URL, COM_OFFERS_ASIN)
    html_response(mock, url, COM_OFFERS)
    mock.get(url, body="<p>not found</p>", status=404, content_type=TEXT_HTML_UTF8)
    offers = client.offers(COM_OFFERS_ASIN, pages=3)
    assert len(mock.calls) == 2
    assert [error.url for error in offers.parse_errors] == [request_urls(mock)[1]]
    assert "pageno=2" in offers.parse_errors[0].url


def test_offers_first_page_fails(client: ProductsClient, mock: responses.RequestsMock) -> None:
    mock.get(offers_url(), body=BROKEN_PAGE, content_type=TEXT_HTML_UTF8)
    with pytest.raises(ProductsError, match="The page lists no offers"):
        client.offers(DE_PRODUCT_ASIN)


def test_offers_no_pages(client: ProductsClient) -> None:
    with pytest.raises(ProductsError, match="At least one page"):
        client.offers(DE_PRODUCT_ASIN, pages=0)


def test_seller(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, f"{DE_BASE_URL}/sp?seller={DE_SELLER_ID}", DE_SELLER)
    seller = client.seller(f"{DE_BASE_URL}/sp?ie=UTF8&seller={DE_SELLER_ID}&asin={DE_PRODUCT_ASIN}")
    assert request_urls(mock) == [f"{DE_BASE_URL}/sp?seller={DE_SELLER_ID}"]
    assert (seller.id, seller.name, seller.url) == (DE_SELLER_ID, "AnkerDirect DE", request_urls(mock)[0])


def test_seller_not_found(client: ProductsClient, mock: responses.RequestsMock) -> None:
    mock.get(f"{DE_BASE_URL}/sp?seller={DE_SELLER_ID}", body="<p>not found</p>", status=404)
    with pytest.raises(NotFoundError):
        client.seller(DE_SELLER_ID)


def test_seller_broken(client: ProductsClient, mock: responses.RequestsMock) -> None:
    mock.get(f"{DE_BASE_URL}/sp?seller={DE_SELLER_ID}", body=BROKEN_PAGE, content_type=TEXT_HTML_UTF8)
    with pytest.raises(ProductsError, match="The page has no seller name"):
        client.seller(DE_SELLER_ID)


@pytest.mark.parametrize(
    "value",
    [
        DE_SELLER_ID,
        f" {DE_SELLER_ID} ",
        f"{DE_BASE_URL}/sp?seller={DE_SELLER_ID}",
        f"{DE_BASE_URL}/-/en/gp/aag/main?seller={DE_SELLER_ID}&isAmazonFulfilled=1",
    ],
)
def test_seller_id_of(client: ProductsClient, value: str) -> None:
    assert client.seller_id_of(value) == DE_SELLER_ID


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("a2pgpjl0bblhlx", "is no seller ID or URL"),
        ("B0DXDTX47W", "is no seller ID or URL"),
        (f"https://www.amazon.com/sp?seller={DE_SELLER_ID}", "is not a page of https://www.amazon.de"),
        (f"{DE_BASE_URL}/sp?seller=", "is no seller ID or URL"),
        (f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}", "is no seller ID or URL"),
    ],
)
def test_seller_id_of_invalid(client: ProductsClient, value: str, message: str) -> None:
    with pytest.raises(ProductsError, match=message):
        client.seller_id_of(value)


def test_reviews(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_REVIEWS_URL, DE_REVIEWS)
    reviews = client.reviews(f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}")
    assert request_urls(mock) == [f"{DE_BASE_URL}/product-reviews/{DE_PRODUCT_ASIN}"]
    assert (reviews.asin, reviews.url, reviews.pages, reviews.parse_errors) == (
        DE_PRODUCT_ASIN,
        request_urls(mock)[0],
        1,
        [],
    )
    assert (reviews.rating_count, reviews.review_count, len(reviews.reviews)) == (8886, 3036, 10)
    assert reviews.filters == ReviewFilters()
    assert reviews.title is not None
    assert reviews.rating_histogram[5] == 90


def test_reviews_pages(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_REVIEWS_URL, DE_REVIEWS)
    mock.post(DE_REVIEWS_AJAX_URL, body=read_fixture(DE_REVIEWS_PAGE_2), content_type=TEXT_HTML_UTF8)
    filters = ReviewFilters(sort=ReviewSort.RECENT, stars=ReviewStars.CRITICAL, verified=True, keywords=" kabel ")
    reviews = client.reviews(DE_PRODUCT_ASIN, filters=filters, pages=2)
    first, second = mock.calls
    assert params(first.request.url or "") == {
        "sortBy": ["recent"],
        "reviewerType": ["avp_only_reviews"],
        "filterByStar": ["critical"],
        "filterByKeyword": ["kabel"],
    }
    assert second.request.url == f"{DE_BASE_URL}/portal/customer-reviews/ajax/reviews/get/ref=cm_cr_arp_d_paging_btm_2"
    assert second.request.method == "POST"
    form = parse_qs(str(second.request.body), keep_blank_values=True)
    assert form["asin"] == [DE_PRODUCT_ASIN]
    assert form["pageNumber"] == ["2"]
    assert form["nextPageToken"] == ["page-2-token"]
    assert form["reftag"] == ["cm_cr_arp_d_paging_btm_2"]
    assert (form["sortBy"], form["filterByStar"], form["mediaType"]) == (["recent"], ["critical"], [""])
    assert second.request.headers["anti-csrftoken-a2z"] == "csrf-token"
    assert second.request.headers["Referer"] == first.request.url
    assert second.request.headers["X-Requested-With"] == "XMLHttpRequest"
    assert (reviews.pages, len(reviews.reviews), reviews.parse_errors) == (2, 20, [])


def test_reviews_pages_known_reviews(client: ProductsClient, mock: responses.RequestsMock) -> None:
    """Reviews that a later page lists again are kept once, and the last page ends the reviews."""
    html_response(mock, DE_REVIEWS_URL, DE_REVIEWS)
    again = "<li data-hook='review' id='R1UWACG993CH8K'><span data-hook='review-title'>Again</span></li>"
    new = "<li data-hook='review' id='RNEW'><span data-hook='review-title'>New</span></li>"
    stream = json.dumps(["append", "#cm_cr-review_list", again + new])
    mock.post(DE_REVIEWS_AJAX_URL, body=stream, content_type=TEXT_HTML_UTF8)
    reviews = client.reviews(DE_PRODUCT_ASIN, pages=5)
    assert (len(mock.calls), reviews.pages, len(reviews.reviews)) == (2, 2, 11)
    assert reviews.reviews[0].title == "Robustes Kabel, lädt schnell"
    assert reviews.reviews[-1].id == "RNEW"


def test_reviews_last_page(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_REVIEWS_URL, DE_REVIEWS_NONE)
    reviews = client.reviews(DE_PRODUCT_ASIN, pages=3)
    assert (len(mock.calls), reviews.pages, reviews.reviews, reviews.parse_errors) == (1, 1, [], [])


def test_reviews_without_token(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html = read_fixture(DE_REVIEWS).replace('id="cr-state-object"', 'id="no-state"')
    mock.get(DE_REVIEWS_URL, body=html, content_type=TEXT_HTML_UTF8)
    reviews = client.reviews(DE_PRODUCT_ASIN, pages=2)
    assert (len(mock.calls), reviews.pages, len(reviews.reviews)) == (1, 1, 10)
    assert [(error.message, error.selector) for error in reviews.parse_errors] == [
        ("The page has no token to load the next page of reviews with", "#cr-state-object[data-state]")
    ]


def test_reviews_later_page_fails(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_REVIEWS_URL, DE_REVIEWS)
    mock.post(DE_REVIEWS_AJAX_URL, body="<html>Not a stream</html>", content_type=TEXT_HTML_UTF8)
    reviews = client.reviews(DE_PRODUCT_ASIN, pages=3)
    # The second page is tried twice, then the reviews end
    assert (len(mock.calls), reviews.pages, len(reviews.reviews)) == (3, 1, 10)
    assert [error.message for error in reviews.parse_errors] == ["The page is no stream of updates"]


def test_reviews_later_page_captcha(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_REVIEWS_URL, DE_REVIEWS)
    mock.post(DE_REVIEWS_AJAX_URL, body=CAPTCHA_PAGE, content_type=TEXT_HTML_UTF8)
    with pytest.raises(CaptchaError):
        client.reviews(DE_PRODUCT_ASIN, pages=3)
    # A captcha is not retried
    assert len(mock.calls) == 2


def test_reviews_later_page_missing(client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_REVIEWS_URL, DE_REVIEWS)
    mock.post(DE_REVIEWS_AJAX_URL, body="<p>not found</p>", status=404, content_type=TEXT_HTML_UTF8)
    reviews = client.reviews(DE_PRODUCT_ASIN, pages=3)
    assert (len(mock.calls), reviews.pages) == (2, 1)
    assert [error.url for error in reviews.parse_errors] == [request_urls(mock)[1]]


def test_reviews_data_pages(es_client: ProductsClient, mock: responses.RequestsMock) -> None:
    """The page that builds its reviews from JSON loads the next page as JSON too."""
    html_response(mock, ES_REVIEWS_URL, ES_REVIEWS)
    mock.get(ES_REVIEWS_DATA_URL, body=read_fixture(ES_REVIEWS_PAGE_2), content_type="application/json")
    reviews = es_client.reviews(ES_REVIEWS_ASIN, pages=2)
    first, second = mock.calls
    url = second.request.url or ""
    assert url.startswith(f"{ES_BASE_URL}/portal/customer-reviews/ajax/reviews/get/?asin={ES_REVIEWS_ASIN}&")
    query = params(url)
    assert (query["pageNumber"], query["nextPageToken"]) == (["2"], ["page-2-token"])
    assert (query["arpContractVersion"], query["arpMobileDetails"]) == (["13"], ["1"])
    assert second.request.method == "GET"
    assert second.request.headers["Accept"] == "application/vnd.customer-reviews.react+json"
    assert second.request.headers["anti-csrftoken-a2z"] == "csrf-token"
    assert second.request.headers["Referer"] == first.request.url
    assert (reviews.pages, len(reviews.reviews), reviews.parse_errors) == (2, 20, [])


def test_reviews_data_last_page(es_client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, ES_REVIEWS_URL, ES_REVIEWS)
    page = json.loads(read_fixture(ES_REVIEWS_PAGE_2))
    del page["payload"]["pagination"]
    mock.get(ES_REVIEWS_DATA_URL, body=json.dumps(page), content_type="application/json")
    reviews = es_client.reviews(ES_REVIEWS_ASIN, pages=5)
    assert (len(mock.calls), reviews.pages, len(reviews.reviews), reviews.parse_errors) == (2, 2, 20, [])


def test_reviews_data_without_token(es_client: ProductsClient, mock: responses.RequestsMock) -> None:
    html = read_fixture(ES_REVIEWS).replace('id="arp-host-bootstrap"', 'id="no-host"')
    mock.get(ES_REVIEWS_URL, body=html, content_type=TEXT_HTML_UTF8)
    reviews = es_client.reviews(ES_REVIEWS_ASIN, pages=2)
    assert (len(mock.calls), reviews.pages, len(reviews.reviews)) == (1, 1, 10)
    assert [(error.message, error.selector) for error in reviews.parse_errors] == [
        ("The page has no token to load the next page of reviews with", "script#arp-host-bootstrap")
    ]


def test_reviews_data_later_page_fails(es_client: ProductsClient, mock: responses.RequestsMock) -> None:
    html_response(mock, ES_REVIEWS_URL, ES_REVIEWS)
    mock.get(ES_REVIEWS_DATA_URL, body="<html>No JSON</html>", content_type=TEXT_HTML_UTF8)
    reviews = es_client.reviews(ES_REVIEWS_ASIN, pages=3)
    # The second page is tried twice, then the reviews end
    assert (len(mock.calls), reviews.pages, len(reviews.reviews)) == (3, 1, 10)
    assert [error.message for error in reviews.parse_errors] == ["The page of reviews is no JSON"]


def test_reviews_signed_out(client: ProductsClient, mock: responses.RequestsMock) -> None:
    sign_in = f"{DE_BASE_URL}/ap/signin?openid.return_to=x"
    mock.get(DE_REVIEWS_URL, status=302, headers={"Location": sign_in})
    with pytest.raises(SessionExpiredError):
        client.reviews(DE_PRODUCT_ASIN)


def test_reviews_first_page_fails(client: ProductsClient, mock: responses.RequestsMock) -> None:
    mock.get(DE_REVIEWS_URL, body=BROKEN_PAGE, content_type=TEXT_HTML_UTF8)
    with pytest.raises(ProductsError, match="no list of reviews"):
        client.reviews(DE_PRODUCT_ASIN)


def test_reviews_no_pages(client: ProductsClient) -> None:
    with pytest.raises(ProductsError, match="At least one page"):
        client.reviews(DE_PRODUCT_ASIN, pages=0)
