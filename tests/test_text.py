from decimal import Decimal

from amazon_products.models import (
    Category,
    FilterGroup,
    FilterOption,
    Money,
    SearchFilters,
    SearchQuery,
    SearchResult,
    SearchResultItem,
)
from amazon_products.text import format_filters, format_money, format_search_item, format_search_result

URL = "https://www.amazon.de/s?k=kabel"


def item(**fields: object) -> SearchResultItem:
    defaults: dict[str, object] = {
        "asin": "B000000001",
        "title": "Cable",
        "url": "https://www.amazon.de/dp/B000000001",
        "position": 1,
        "sponsored": False,
    }
    return SearchResultItem(**{**defaults, **fields})  # type: ignore[arg-type]


def result(items: list[SearchResultItem], total: int | None, more: bool = False, pages: int = 1) -> SearchResult:
    return SearchResult(SearchQuery("kabel"), URL, items, total, more, pages, [])


def eur(amount: str) -> Money:
    return Money(Decimal(amount), "EUR")


def test_format_money() -> None:
    assert format_money(eur("1.50")) == "1.50 EUR"
    assert format_money(None) is None


def test_format_search_item_full() -> None:
    text = format_search_item(
        item(
            price=eur("10.98"),
            list_price=eur("12.99"),
            list_price_label="RRP",
            unit_price=eur("2.75"),
            unit="count",
            rating=Decimal("4.6"),
            rating_count=15658,
            prime=True,
            sponsored=True,
            badges=["Best Seller"],
            bought_past_month="3K+ bought in past month",
            delivery="FREE delivery Today",
        ),
        12,
    )
    assert text == (
        " 12. B000000001  10.98 EUR  RRP: 12.99 EUR  (2.75 EUR/count)  4.6★ (15,658)  Prime  Sponsored\n"
        "     Cable\n"
        "     Best Seller · 3K+ bought in past month · FREE delivery Today"
    )


def test_format_search_item_partial() -> None:
    text = format_search_item(item(list_price=eur("2"), unit_price=eur("1"), rating=Decimal("4")), 1)
    assert text == "  1. B000000001  List: 2 EUR  (1 EUR)  4★\n     Cable"


def test_format_search_result() -> None:
    assert format_search_result(result([item()], None)).endswith(f"\n\n1 result shown, from 1 page: {URL}")
    assert format_search_result(result([], None)) == f"\n0 results shown, from 1 page: {URL}"
    many = format_search_result(result([item(), item()], 20000, more=True, pages=2))
    assert many.endswith(f"\n\n2 of over 20,000 results shown, from 2 pages: {URL}")
    assert format_search_result(result([item()], 82)).endswith(f"1 of 82 results shown, from 1 page: {URL}")


def test_format_filters() -> None:
    filters = SearchFilters(
        SearchQuery("kabel"),
        URL,
        [
            FilterGroup(
                "p_123", "Brands", [FilterOption("Anker", "p_123:3271", True), FilterOption("UGREEN", "p_123:1")]
            ),
            FilterGroup("p_72", "Customer Review", [FilterOption("4 Stars & Up", "p_72:4")]),
        ],
        [Category("aps", "All Departments"), Category("computers", "Computers")],
        [],
    )
    assert format_filters(filters) == (
        "Brands (p_123)\n"
        "  [x] Anker   p_123:3271\n"
        "  [ ] UGREEN  p_123:1\n"
        "\n"
        "Customer Review (p_72)\n"
        "  [ ] 4 Stars & Up  p_72:4\n"
        "\n"
        "Departments (--category)\n"
        "  aps        All Departments\n"
        "  computers  Computers"
    )
    assert format_filters(SearchFilters(SearchQuery("kabel"), URL, [], [], [])) == ""
