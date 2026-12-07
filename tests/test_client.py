from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
import responses

from amazon_products.client import ProductsClient
from amazon_products.exceptions import FilterError, NotFoundError, ProductsError
from amazon_products.models import Category, SearchQuery
from tests.conftest import (
    DE_ANKER,
    DE_BASE_URL,
    DE_FOUR_STARS,
    DE_PRIME,
    DE_PRODUCT,
    DE_PRODUCT_ASIN,
    DE_SEARCH,
    DE_SEARCH_FILTERED,
    DE_SEARCH_PAGE_2,
    DE_SEARCH_URL,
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
