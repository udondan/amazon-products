from decimal import Decimal
from urllib.parse import parse_qs, urlparse

import pytest

from amazon_products import query as q
from amazon_products.exceptions import FilterError
from amazon_products.locales.base import ProductsLocale
from amazon_products.models import Condition, FilterGroup, FilterOption, SearchQuery, Sort
from tests.conftest import DE_BASE_URL

GROUPS = [
    FilterGroup("p_85", "Delivery", [FilterOption("All Prime", "p_85:1")]),
    FilterGroup("p_72", "Customer Review", [FilterOption("4 Stars & Up", "p_72:4")]),
    FilterGroup("p_123", "Brands", [FilterOption("Anker", "p_123:3271"), FilterOption("UGREEN", "p_123:48431")]),
    FilterGroup("p_n_condition-type", "Condition", [FilterOption("New", "p_n_condition-type:9")]),
    FilterGroup("p_n_deal_type", "Deals & Savings", [FilterOption("All Savings", "p_n_deal_type:7")]),
    FilterGroup("p_n_g-1", "Length", [FilterOption("1 to 1.49 m", "p_n_g-1:5")]),
]


def resolved(query: SearchQuery, locale: ProductsLocale) -> list[str | None]:
    return [q.resolve(named, GROUPS) for named in q.named_filters(query, locale)]


def test_named_filters(de: ProductsLocale) -> None:
    query = SearchQuery(
        "kabel",
        prime=True,
        min_rating=4,
        condition=Condition.NEW,
        deals=True,
        brands=["anker"],
        filters=[("length", "1 TO 1.49 m"), ("p_n_g-1", "1 to 1.49 m")],
    )
    names = [named.name for named in q.named_filters(query, de)]
    assert names == [
        "--prime",
        "--min-rating 4",
        "--condition new",
        "--deals",
        "--brand anker",
        "--filter length=1 TO 1.49 m",
        "--filter p_n_g-1=1 to 1.49 m",
    ]
    assert resolved(query, de) == [
        "p_85:1",
        "p_72:4",
        "p_n_condition-type:9",
        "p_n_deal_type:7",
        "p_123:3271",
        "p_n_g-1:5",
        "p_n_g-1:5",
    ]
    assert q.named_filters(SearchQuery("kabel"), de) == []


def test_unresolved(de: ProductsLocale) -> None:
    query = SearchQuery("kabel", min_rating=3, condition=Condition.USED, brands=["Delock"], filters=[("Color", "Red")])
    assert resolved(query, de) == [None, None, None, None]
    named = q.named_filters(query, de)
    assert [n.fallback for n in named] == [None, None, "p_89:Delock", None]
    assert str(q.unresolved_error(named[0], GROUPS)) == (
        "The results page offers no filter for --min-rating 3. Customer Review offers: 4 Stars & Up."
    )
    assert str(q.unresolved_error(named[3], GROUPS)) == (
        "The results page offers no filter for --filter Color=Red. Its filter groups are: Brands, Condition, "
        "Customer Review, Deals & Savings, Delivery, Length."
    )
    assert str(q.unresolved_error(named[3], [])) == (
        "The results page offers no filter for --filter Color=Red. Its filter groups are: none."
    )


def test_fixed_refinements() -> None:
    query = SearchQuery(
        "kabel",
        node="340843031",
        min_price=Decimal("5.5"),
        max_price=Decimal("20"),
        sellers=["A2PGPJL0BBLHLX"],
        refinements=["p_n_g-1:5"],
    )
    assert q.fixed_refinements(query) == ["n:340843031", "p_36:550-2000", "p_6:A2PGPJL0BBLHLX", "p_n_g-1:5"]
    assert q.fixed_refinements(SearchQuery("kabel", min_price=Decimal("20"))) == ["p_36:2000-"]
    assert q.fixed_refinements(SearchQuery("kabel", max_price=Decimal("9.999"))) == ["p_36:-1000"]
    assert q.fixed_refinements(SearchQuery("kabel")) == []


def test_merge_refinements() -> None:
    merged = q.merge_refinements(["p_123:3271", "p_72:4", "p_123:48431|3271", "p_36:-500"])
    assert merged == "p_123:3271|48431,p_72:4,p_36:-500"


@pytest.mark.parametrize("value", ["p_123", "p_123:", ":3271"])
def test_merge_refinements_malformed(value: str) -> None:
    with pytest.raises(FilterError, match="is not a filter value, which looks like p_123:3271"):
        q.merge_refinements([value])


def test_search_url() -> None:
    query = SearchQuery("usb c kabel", category="computers", sort=Sort.PRICE_ASC)
    url = q.search_url(DE_BASE_URL, query, ["p_72:4", "p_123:3271"], page=3)
    assert url.startswith(f"{DE_BASE_URL}/s?")
    assert parse_qs(urlparse(url).query) == {
        "k": ["usb c kabel"],
        "i": ["computers"],
        "rh": ["p_72:4,p_123:3271"],
        "s": ["price-asc-rank"],
        "page": ["3"],
    }
    assert q.search_url(DE_BASE_URL, SearchQuery("kabel", sort=Sort.RELEVANCE), []) == f"{DE_BASE_URL}/s?k=kabel"
