"""The data read from Amazon's pages. All models are plain dataclasses, see :mod:`amazon_products.serialize`."""

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum


class Sort(Enum):
    """The orders of search results, by the value of Amazon's ``s`` parameter."""

    RELEVANCE = "relevanceblender"
    PRICE_ASC = "price-asc-rank"
    PRICE_DESC = "price-desc-rank"
    RATING = "review-rank"
    NEWEST = "date-desc-rank"
    BESTSELLERS = "exact-aware-popularity-rank"


class Condition(Enum):
    NEW = "new"
    USED = "used"
    RENEWED = "renewed"


@dataclass(frozen=True)
class Money:
    amount: Decimal
    #: ISO 4217 code, e.g. ``EUR``.
    currency: str


@dataclass
class ParseError:
    """A page that could not be loaded or read, so the result is incomplete."""

    url: str
    message: str
    #: CSS selector of the element that was not found, if any.
    selector: str | None = None
    #: Where the page was saved for analysis, if it was received.
    html_path: str | None = None


@dataclass
class SearchQuery:
    """A search and its filters, see :meth:`amazon_products.client.ProductsClient.search`.

    Named filters (``prime``, ``min_rating``, ``condition``, ``deals``, ``brands`` and ``filters``) are offered by
    the results page with IDs that differ by site and search. They are resolved through the filters of the first
    results page, which costs one further request.
    """

    keywords: str
    #: Search alias of a department (``i``), e.g. ``electronics``.
    category: str | None = None
    #: Browse node ID of a category (``rh=n:…``).
    node: str | None = None
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    brands: list[str] = field(default_factory=list)
    #: Minimum average rating in stars (1 to 4), as far as the page offers it.
    min_rating: int | None = None
    prime: bool = False
    condition: Condition | None = None
    #: Only deals and discounts.
    deals: bool = False
    #: Seller IDs (``rh=p_6:…``).
    sellers: list[str] = field(default_factory=list)
    #: Filters by the title of their group and their label, e.g. ``("Brands", "Anker")``.
    filters: list[tuple[str, str]] = field(default_factory=list)
    #: Raw filter values (``rh``), e.g. ``p_123:3271``, as listed by ``filters``.
    refinements: list[str] = field(default_factory=list)
    sort: Sort | None = None


@dataclass
class SearchResultItem:
    """A product of a results page."""

    asin: str
    title: str
    url: str
    #: 1-based position on the results page, ads included.
    position: int
    sponsored: bool
    image_url: str | None = None
    price: Money | None = None
    #: The crossed-out price, see :attr:`list_price_label`.
    list_price: Money | None = None
    #: What the crossed-out price is, as the page labels it, e.g. ``RRP``, ``Was``, ``List`` or ``Typical``.
    list_price_label: str | None = None
    unit_price: Money | None = None
    #: The unit of :attr:`unit_price`, e.g. ``count`` or ``kg``.
    unit: str | None = None
    #: Average rating in stars, 1 to 5.
    rating: Decimal | None = None
    rating_count: int | None = None
    #: E.g. ``3K+ bought in past month``.
    bought_past_month: str | None = None
    prime: bool = False
    #: Labels such as ``Best Seller``, ``Overall Pick`` or ``Limited time deal``.
    badges: list[str] = field(default_factory=list)
    #: E.g. ``Save 5% with coupon``.
    coupon: str | None = None
    #: Further savings, e.g. ``Buy 4, save 5%``.
    savings: str | None = None
    #: The delivery promise, e.g. ``FREE delivery Today 11:00 - 15:00``.
    delivery: str | None = None
    #: Other offers, e.g. ``More buying choices €9.14 (6+ used & new offers)``.
    other_offers: str | None = None


@dataclass
class FilterOption:
    """An option of a filter group of a results page."""

    label: str
    #: The ``rh`` value, e.g. ``p_123:3271``, for :attr:`SearchQuery.refinements`.
    value: str
    #: The option is applied to the search.
    active: bool = False


@dataclass
class FilterGroup:
    """A group of filters of a results page, e.g. brands."""

    #: Amazon's key of the group, e.g. ``p_123`` for brands or ``n`` for departments.
    key: str
    title: str
    options: list[FilterOption] = field(default_factory=list)


@dataclass
class Category:
    """A search alias, for :attr:`SearchQuery.category`."""

    alias: str
    name: str


@dataclass
class SearchPage:
    """One results page."""

    url: str
    page: int
    items: list[SearchResultItem]
    filters: list[FilterGroup]
    #: The number of results Amazon states, e.g. 82, or 1000 for "over 1,000". ``None`` if it states none.
    total_results: int | None = None
    #: Amazon states a lower bound only ("over 1,000").
    total_results_more: bool = False
    has_next_page: bool = False


@dataclass
class SearchResult:
    """The results of a search, over all loaded pages."""

    query: SearchQuery
    url: str
    items: list[SearchResultItem]
    total_results: int | None
    total_results_more: bool
    pages: int
    #: The filters of the first results page.
    filters: list[FilterGroup]
    parse_errors: list[ParseError] = field(default_factory=list)


@dataclass
class SearchFilters:
    """The filters a search offers: filter groups, the search aliases of departments and the sort orders."""

    query: SearchQuery
    url: str
    groups: list[FilterGroup]
    categories: list[Category]
    sorts: list[str]
