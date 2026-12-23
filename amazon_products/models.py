"""The data read from Amazon's pages. All models are plain dataclasses, see :mod:`amazon_products.serialize`."""

import datetime
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum


class Language(Enum):
    """The language of the pages requested."""

    #: English, on every site that offers it.
    ENGLISH = "english"
    #: The site's own language, e.g. German on amazon.de.
    NATIVE = "native"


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


@dataclass
class Breadcrumb:
    """A category of a product's path in the catalog, e.g. ``USB Cables``."""

    name: str
    #: Browse node ID, for :attr:`SearchQuery.node`.
    node: str | None = None


@dataclass
class BestSellersRank:
    """The rank of a product in a category of the best sellers, e.g. 7 in ``Computer & Accessories``."""

    rank: int
    category: str


@dataclass
class VariationOption:
    """An option of a variation, e.g. the size ``1,8m``, and the product of that option."""

    asin: str
    label: str
    #: The product shown is this option.
    selected: bool = False
    #: Amazon offers the option.
    available: bool = True


@dataclass
class Variation:
    """A dimension in which a product varies, e.g. its size or colour."""

    #: Amazon's key of the dimension, e.g. ``size_name``.
    key: str
    #: The name of the dimension as the page shows it, e.g. ``Size Name``.
    name: str
    #: The option of the product shown, e.g. ``1,8m``.
    selected: str | None = None
    options: list[VariationOption] = field(default_factory=list)


@dataclass
class ProductReview:
    """A customer review, of a product page or of the page of all reviews."""

    id: str
    #: Stars, 1 to 5.
    rating: int | None = None
    title: str | None = None
    #: The name the author shows publicly.
    author: str | None = None
    date: datetime.date | None = None
    #: The country the review was written in, e.g. ``Germany``.
    country: str | None = None
    #: The variant reviewed, e.g. ``Colour Name: White Size Name: 0,9 m``.
    variant: str | None = None
    verified_purchase: bool = False
    text: str | None = None
    helpful_count: int = 0
    #: The pictures of the review in full size.
    images: list[str] = field(default_factory=list)


@dataclass
class Product:
    """The details of a product page (``/dp/ASIN``)."""

    asin: str
    url: str
    title: str
    brand: str | None = None
    #: The brand's store on Amazon.
    store_url: str | None = None
    breadcrumbs: list[Breadcrumb] = field(default_factory=list)
    price: Money | None = None
    #: The crossed-out price, see :attr:`list_price_label`.
    list_price: Money | None = None
    #: What the crossed-out price is, as the page labels it, e.g. ``RRP`` or ``List Price``.
    list_price_label: str | None = None
    #: The saving against the list price in percent, e.g. 15.
    savings_percent: int | None = None
    unit_price: Money | None = None
    #: The unit of :attr:`unit_price`, e.g. ``count`` or ``kg``.
    unit: str | None = None
    #: E.g. ``Apply 20% voucher``.
    coupon: str | None = None
    #: E.g. ``Limited time deal``.
    deal: str | None = None
    #: Further savings, e.g. ``Buy 4, save 5%``.
    promotions: list[str] = field(default_factory=list)
    #: E.g. ``In stock``.
    availability: str | None = None
    #: The delivery promise, e.g. ``FREE delivery Today 11:00 - 15:00``.
    delivery: str | None = None
    #: The fastest delivery, if one is offered, e.g. ``Or fastest delivery Monday, December 14``.
    fastest_delivery: str | None = None
    #: The seller of the offer in the buy box.
    sold_by: str | None = None
    #: The ID of :attr:`sold_by`, for :attr:`SearchQuery.sellers`. ``None`` if the page links no seller profile.
    seller_id: str | None = None
    ships_from: str | None = None
    #: Other offers, e.g. ``New (4) from €12.99``.
    other_offers: str | None = None
    #: Average rating in stars, 1 to 5.
    rating: Decimal | None = None
    rating_count: int | None = None
    #: The share of the ratings in percent by stars, e.g. ``{5: 90, 4: 7, 3: 2, 2: 0, 1: 1}``.
    rating_histogram: dict[int, int] = field(default_factory=dict)
    #: E.g. ``5K+ bought in past month``.
    bought_past_month: str | None = None
    #: Labels such as ``Amazon's Choice``.
    badges: list[str] = field(default_factory=list)
    #: The bullet points "About this item".
    features: list[str] = field(default_factory=list)
    description: str | None = None
    #: Technical details and product information as the page lists them, e.g. ``{"Item Weight": "50 g"}``.
    details: dict[str, str] = field(default_factory=dict)
    best_sellers_rank: list[BestSellersRank] = field(default_factory=list)
    date_first_available: datetime.date | None = None
    variations: list[Variation] = field(default_factory=list)
    #: The product images in full size, the main image first.
    images: list[str] = field(default_factory=list)
    #: The reviews shown on the product page.
    reviews: list[ProductReview] = field(default_factory=list)


class OfferFilter(Enum):
    """The filters of the offers of a product, by their ID on Amazon's page of all offers."""

    NEW = "new"
    USED = "used"
    USED_LIKE_NEW = "usedLikeNew"
    USED_VERY_GOOD = "usedVeryGood"
    USED_GOOD = "usedGood"
    USED_ACCEPTABLE = "usedAcceptable"
    COLLECTIBLE = "collectible"
    PRIME = "primeEligible"
    FREE_SHIPPING = "freeShipping"


@dataclass
class Offer:
    """An offer of a product by one seller."""

    price: Money | None = None
    #: The crossed-out price, e.g. the ``List Price`` of a used book.
    list_price: Money | None = None
    unit_price: Money | None = None
    #: The unit of :attr:`unit_price`, e.g. ``count``.
    unit: str | None = None
    #: The cost of the delivery, zero if it is free (maybe only above a minimum order, see :attr:`delivery`).
    shipping: Money | None = None
    #: As the page names it, e.g. ``New`` or ``Used - Very Good``.
    condition: str | None = None
    #: The seller's description of the condition of a used item.
    condition_comment: str | None = None
    seller_name: str | None = None
    #: The ID of the seller's profile, for ``seller``. ``None`` if the page links none, e.g. for Amazon.
    seller_id: str | None = None
    #: The seller's average rating in stars, 1 to 5.
    seller_rating: Decimal | None = None
    seller_rating_count: int | None = None
    #: The share of positive ratings in percent, see :attr:`seller_positive_period`.
    seller_positive_percent: int | None = None
    #: The period of :attr:`seller_positive_percent`, e.g. ``last 12 months`` or ``lifetime``.
    seller_positive_period: str | None = None
    ships_from: str | None = None
    #: The delivery promise, e.g. ``FREE delivery Tomorrow, 8 December``.
    delivery: str | None = None
    prime: bool = False
    #: Further savings, e.g. ``Buy 4, save 5%``.
    promotions: list[str] = field(default_factory=list)
    #: The featured offer, which Amazon shows on top of the others, whatever the filters.
    featured: bool = False


@dataclass
class OffersPage:
    """One page of the offers of a product, see :class:`ProductOffers`."""

    url: str
    title: str | None
    offers: list[Offer]
    #: The number of offers that match the filters, without the featured one. Only the first page states it.
    total_offers: int | None


@dataclass
class ProductOffers:
    """The offers of a product, from Amazon's page of all offers."""

    asin: str
    url: str
    title: str | None = None
    filters: list[OfferFilter] = field(default_factory=list)
    offers: list[Offer] = field(default_factory=list)
    #: The number of offers that match the filters, without the featured one, as the first page states it.
    total_offers: int | None = None
    #: The number of pages loaded.
    pages: int = 0
    #: Pages after the first that could not be loaded or read, so :attr:`offers` is incomplete.
    parse_errors: list[ParseError] = field(default_factory=list)


@dataclass
class SellerRating:
    """The rating of a seller over one period."""

    #: E.g. ``1 month``, ``12 months`` or ``Lifetime``.
    period: str
    #: Average rating in stars, 1 to 5.
    rating: Decimal | None = None
    count: int | None = None


@dataclass
class SellerFeedback:
    """A customer's rating of a seller."""

    #: Stars, 1 to 5.
    rating: int | None = None
    text: str | None = None
    #: The name the customer shows publicly.
    author: str | None = None
    date: datetime.date | None = None
    #: Amazon's note on the rating, e.g. that it struck it out because Amazon fulfilled the order.
    amazon_message: str | None = None
    #: The seller's answer.
    response: str | None = None


@dataclass
class Seller:
    """The profile of a seller (``/sp?seller=ID``)."""

    id: str
    url: str
    name: str
    #: The average rating in stars of the last 12 months, see :attr:`ratings` for other periods.
    rating: Decimal | None = None
    #: The share of positive ratings of the last 12 months in percent.
    positive_percent: int | None = None
    #: The number of ratings of the last 12 months.
    rating_count: int | None = None
    #: The average ratings over the periods the page shows, the shortest first.
    ratings: list[SellerRating] = field(default_factory=list)
    #: The share of the ratings in percent by stars, e.g. ``{5: 94, 4: 5, 3: 0, 2: 0, 1: 1}``.
    rating_histogram: dict[int, int] = field(default_factory=dict)
    customer_service_phone: str | None = None
    #: The seller's legal information as the page lists it, e.g. ``{"Business Name": "Example Ltd"}``.
    business_details: dict[str, str] = field(default_factory=dict)
    #: The lines of the business address.
    business_address: list[str] = field(default_factory=list)
    #: The latest ratings of customers that the page shows.
    feedback: list[SellerFeedback] = field(default_factory=list)


class ReviewSort(Enum):
    """The orders of reviews, by the value of Amazon's ``sortBy`` parameter."""

    HELPFUL = "helpful"
    RECENT = "recent"


class ReviewStars(Enum):
    """The filters of reviews by their stars, by the value of Amazon's ``filterByStar`` parameter."""

    FIVE = "five_star"
    FOUR = "four_star"
    THREE = "three_star"
    TWO = "two_star"
    ONE = "one_star"
    #: 4 and 5 stars.
    POSITIVE = "positive"
    #: 1 to 3 stars.
    CRITICAL = "critical"


@dataclass
class ReviewFilters:
    """The filters and the order of the reviews of a product, see :meth:`ProductsClient.reviews`."""

    sort: ReviewSort | None = None
    stars: ReviewStars | None = None
    #: Only reviews of verified purchases.
    verified: bool = False
    #: Only reviews with pictures or videos.
    media: bool = False
    #: Only reviews of the variant of the ASIN, e.g. its colour, not of all variants.
    current_format: bool = False
    #: Only reviews that contain these words.
    keywords: str | None = None


@dataclass
class ReviewsPaging:
    """What the next page of reviews is requested with: the page shows them with a button that posts a form."""

    #: The token of the next page, which Amazon gives with each page.
    next_page_token: str
    #: The number of the next page.
    page_number: str
    #: The tracking value of the button, part of the URL it posts to.
    reftag: str


@dataclass
class ReviewsPage:
    """One page of the reviews of a product, see :class:`ProductReviews`."""

    url: str
    reviews: list[ProductReview]
    #: The button to the next page, ``None`` if there is none.
    paging: ReviewsPaging | None = None
    #: The product's title, the counts and the rating are only on the first page.
    title: str | None = None
    rating: Decimal | None = None
    rating_count: int | None = None
    review_count: int | None = None
    rating_histogram: dict[int, int] = field(default_factory=dict)
    #: The token the next pages are requested with, and the path they are posted to. Only on the first page.
    csrf_token: str | None = None
    ajax_path: str | None = None
    #: The path and query of the next page, on a page that builds its reviews from JSON. ``None`` if there is none.
    next_path: str | None = None


@dataclass
class ProductReviews:
    """The reviews of a product, from Amazon's page of all reviews (``/product-reviews/ASIN``)."""

    asin: str
    url: str
    title: str | None = None
    filters: ReviewFilters = field(default_factory=ReviewFilters)
    #: Average rating in stars, 1 to 5, of all ratings.
    rating: Decimal | None = None
    #: The number of all ratings, with and without text.
    rating_count: int | None = None
    #: The number of reviews that match the filters.
    review_count: int | None = None
    #: The share of all ratings in percent by stars, e.g. ``{5: 90, 4: 7, 3: 2, 2: 0, 1: 1}``.
    rating_histogram: dict[int, int] = field(default_factory=dict)
    reviews: list[ProductReview] = field(default_factory=list)
    #: The number of pages loaded.
    pages: int = 0
    #: Pages after the first that could not be loaded or read, so :attr:`reviews` is incomplete.
    parse_errors: list[ParseError] = field(default_factory=list)
