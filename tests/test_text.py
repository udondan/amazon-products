import datetime
from decimal import Decimal

from amazon_products.models import (
    BestSellersRank,
    Breadcrumb,
    Category,
    FilterGroup,
    FilterOption,
    Money,
    Product,
    ProductReview,
    SearchFilters,
    SearchQuery,
    SearchResult,
    SearchResultItem,
    Variation,
    VariationOption,
)
from amazon_products.product_text import format_product
from amazon_products.text import (
    format_filters,
    format_money,
    format_search_item,
    format_search_result,
)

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


def test_format_product_full() -> None:
    product = Product(
        asin="B000000001",
        url="https://www.amazon.de/dp/B000000001",
        title="Cable",
        brand="Anker",
        breadcrumbs=[Breadcrumb("Cables", "1"), Breadcrumb("USB Cables")],
        price=eur("10.98"),
        list_price=eur("12.99"),
        list_price_label="RRP",
        savings_percent=15,
        unit_price=eur("2.75"),
        unit="count",
        coupon="Apply 20% voucher",
        deal="Limited time deal",
        promotions=["Buy 4, save 5%"],
        availability="In stock",
        delivery="FREE delivery Today",
        fastest_delivery="Or fastest delivery Tomorrow",
        sold_by="Shop",
        seller_id="A1",
        ships_from="Amazon",
        other_offers="New (4) from €12.99",
        rating=Decimal("4.8"),
        rating_count=8867,
        rating_histogram={1: 1, 5: 90, 4: 9},
        bought_past_month="5K+ bought in past month",
        badges=["Amazon's Choice"],
        features=["Fast", "Robust"],
        description="A cable.",
        details={"Item Weight": "50 g"},
        best_sellers_rank=[BestSellersRank(1234, "Electronics"), BestSellersRank(2, "USB Cables")],
        variations=[
            Variation(
                "size_name",
                "Size",
                "1 m",
                [
                    VariationOption("B000000001", "1 m", selected=True),
                    VariationOption("B000000002", "2 m", available=False),
                ],
            )
        ],
        images=["https://m.media-amazon.com/images/I/A.jpg"],
        reviews=[
            ProductReview(
                "R1",
                rating=5,
                title="Great",
                author="Reviewer 1",
                date=datetime.date(2026, 12, 3),
                country="Germany",
                variant="Size: 1 m",
                verified_purchase=True,
                text="Works.",
                helpful_count=2,
            ),
            ProductReview("R2"),
        ],
    )
    assert format_product(product) == (
        "Cable\n"
        "B000000001 · Anker · https://www.amazon.de/dp/B000000001\n"
        "Cables > USB Cables\n\n"
        "Offer:\n"
        "  10.98 EUR  RRP: 12.99 EUR (-15%)  (2.75 EUR/count)\n"
        "  Limited time deal · Apply 20% voucher · Buy 4, save 5%\n"
        "  In stock · FREE delivery Today · Or fastest delivery Tomorrow\n"
        "  Sold by Shop (A1) · ships from Amazon\n"
        "  New (4) from €12.99\n\n"
        "Ratings:\n"
        "  4.8★ (8,867)  5★ 90%  4★ 9%  1★ 1%\n"
        "  Amazon's Choice · 5K+ bought in past month\n\n"
        "Size:\n"
        "  [x] B000000001  1 m\n"
        "  [ ] B000000002  2 m (unavailable)\n\n"
        "About this item:\n"
        "  - Fast\n"
        "  - Robust\n\n"
        "Description:\n"
        "  A cable.\n\n"
        "Details:\n"
        "  Item Weight: 50 g\n"
        "  Best Sellers Rank: #1,234 in Electronics, #2 in USB Cables\n\n"
        "Images:\n"
        "  - https://m.media-amazon.com/images/I/A.jpg\n\n"
        "Review: 5★ Great\n"
        "  Reviewer 1 · Germany · 2026-12-03 · Verified Purchase · 2 found this helpful\n"
        "  Size: 1 m\n"
        "  Works.\n\n"
        "Review:"
    )


def test_format_product_partial() -> None:
    product = Product(
        asin="B000000001",
        url="https://www.amazon.de/dp/B000000001",
        title="Cable",
        list_price=eur("2"),
        unit_price=eur("1"),
        sold_by="Shop",
        rating=Decimal("4"),
    )
    assert format_product(product) == (
        "Cable\n"
        "B000000001 · https://www.amazon.de/dp/B000000001\n\n"
        "Offer:\n"
        "  List: 2 EUR  (1 EUR)\n"
        "  Sold by Shop\n\n"
        "Ratings:\n"
        "  4★"
    )
    assert format_product(Product("B000000001", "https://www.amazon.de/dp/B000000001", "Cable")) == (
        "Cable\nB000000001 · https://www.amazon.de/dp/B000000001"
    )
