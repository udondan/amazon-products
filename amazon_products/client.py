"""The client of the library: search Amazon, read its filters, the details and reviews of products and sellers."""

import json
import logging
import re
from collections.abc import Iterable
from functools import partial
from urllib.parse import ParseResult, parse_qs, urlencode, urlparse

from amazonauth.session import AmazonSession
from bs4 import BeautifulSoup

from amazon_products import query as q
from amazon_products import review_query as rq
from amazon_products.constants import NativeLanguageConstants
from amazon_products.exceptions import NotFoundError, ProductsError
from amazon_products.locales import get_locale
from amazon_products.models import (
    FilterGroup,
    Language,
    OfferFilter,
    OffersPage,
    ParseError,
    Product,
    ProductOffers,
    ProductReviews,
    ReviewFilters,
    SearchFilters,
    SearchPage,
    SearchQuery,
    SearchResult,
    SearchResultItem,
    Seller,
)
from amazon_products.pages import PageLoader
from amazon_products.parse.filters import parse_categories, parse_sorts
from amazon_products.parse.offers import parse_offers_page
from amazon_products.parse.product import parse_product_page
from amazon_products.parse.reviews import parse_reviews_page
from amazon_products.parse.search import ASIN, parse_search_page
from amazon_products.parse.seller import parse_seller_page
from amazon_products.review_pages import load_later_reviews

logger = logging.getLogger(__name__)

#: The most rounds of loading a results page to resolve named filters. Some groups (e.g. the brands of a
#: department) only show up after other filters are applied.
MAX_RESOLVE_ROUNDS = 3
#: The ASIN in the path of a product's URL, e.g. ``/Anker-Cable/dp/B0DXDTX47W/ref=sr_1_1``.
PRODUCT_PATH_ASIN = re.compile(r"/(?:dp|gp/product|gp/aw/d)/(?P<asin>[A-Z0-9]{10})(?:[/?]|$)")
#: The ID of a seller, e.g. ``A2PGPJL0BBLHLX``.
SELLER_ID = re.compile(r"A[A-Z0-9]{5,19}")


class ProductsClient:
    """Search Amazon and read its pages, strictly read-only.

    :param session: A session of amazon-auth. Signed in or not: on some sites (e.g. amazon.de) Amazon's bot
        protection only lets the requests of a signed-in session pass. Its pages are in English, or in the site's
        own language if its config has the ``constants_class``
        :data:`~amazon_products.constants.NATIVE_LANGUAGE_CONSTANTS`.
    :param delay: Seconds to wait between two requests. Up to half of it is added at random.
    :param retry_delay: Seconds to wait before loading a page a second time that could not be loaded or read.
    :param failed_dir: The directory where pages that could not be read are saved, see
        :func:`amazon_products.pages.default_failed_dir`.
    """

    def __init__(
        self,
        session: AmazonSession,
        delay: float = 1.5,
        retry_delay: float = 5.0,
        failed_dir: str | None = None,
    ) -> None:
        self.loader = PageLoader(session, delay=delay, retry_delay=retry_delay, failed_dir=failed_dir)
        self.base_url = self.loader.base_url
        #: The language of the pages, as the session requests them.
        self.language = (
            Language.NATIVE if isinstance(session.config.constants, NativeLanguageConstants) else Language.ENGLISH
        )
        self.locale = get_locale(self.base_url, self.language)

    def search(
        self,
        query: SearchQuery,
        pages: int = 1,
        max_results: int | None = None,
        exclude_sponsored: bool = False,
    ) -> SearchResult:
        """Search with all filters of ``query``.

        :param pages: The most results pages to load.
        :param max_results: The most results to return, ``None`` for all of the loaded pages.
        :param exclude_sponsored: Leave out the sponsored results (ads).
        :raises FilterError: If a named filter of ``query`` is not offered by the results page.
        :raises ProductsError: If the first results page cannot be loaded or read. Later pages that cannot be read
            are listed in :attr:`SearchResult.parse_errors`.
        """
        if pages < 1:
            raise ProductsError("At least one results page must be loaded.")
        refinements = self._refinements(query)
        first = self._first_page(query, refinements)
        items: list[SearchResultItem] = []
        errors: list[ParseError] = []
        page: SearchPage | None = first
        number = 1
        while page is not None:
            items.extend(item for item in page.items if not (exclude_sponsored and item.sponsored))
            if not page.has_next_page or number >= pages or (max_results is not None and len(items) >= max_results):
                break
            number += 1
            url = q.search_url(self.base_url, query, refinements, number)
            page, page_errors = self._load_later_page(url, number)
            errors.extend(page_errors)
        if max_results is not None:
            items = items[:max_results]
        return SearchResult(
            query=query,
            url=first.url,
            items=items,
            total_results=first.total_results,
            total_results_more=first.total_results_more,
            pages=number if page is not None else number - 1,
            filters=first.filters,
            parse_errors=errors,
        )

    def filters(self, query: SearchQuery) -> SearchFilters:
        """The filters, departments and sort orders that the results page of ``query`` offers.

        Each filter's value can be given as :attr:`SearchQuery.refinements` to filter a search with it.
        """
        url = q.search_url(self.base_url, query, self._refinements(query))

        def parse(soup: BeautifulSoup, url: str) -> SearchFilters:
            page = self._parse_search_page(soup, url, 1)
            return SearchFilters(
                query=query,
                url=url,
                groups=page.filters,
                categories=parse_categories(soup),
                sorts=parse_sorts(soup),
            )

        filters, errors = self.loader.load_page(url, "search_1", parse)
        if filters is None:
            raise self._first_page_error(errors)
        return filters

    def product(self, asin_or_url: str) -> Product:
        """The details of a product, by its ASIN or the URL of its page on the session's site.

        :raises ProductsError: If the value is no ASIN or product URL of the site, or the page cannot be loaded or
            read. :class:`~amazon_products.exceptions.NotFoundError` if the product does not exist.
        """
        asin = self.asin_of(asin_or_url)
        url = f"{self.base_url}/dp/{asin}"

        def parse(soup: BeautifulSoup, url: str) -> Product:
            return parse_product_page(soup, url, asin, self.base_url, self.locale)

        product, errors = self.loader.load_page(url, "product", parse)
        if product is None:
            raise self._first_page_error(errors)
        return product

    def offers(self, asin_or_url: str, filters: Iterable[OfferFilter] = (), pages: int = 1) -> ProductOffers:
        """The offers of a product, by its ASIN or the URL of its page on the session's site.

        Amazon lists ten offers on a page, the cheapest first, and the featured offer on top of the first.

        :param filters: Only the offers that match all of them. Conditions are alternatives, e.g.
            :attr:`~OfferFilter.NEW` and :attr:`~OfferFilter.USED_LIKE_NEW`. With filters, the featured offer is
            left out, as Amazon shows it whatever the filters.
        :param pages: The most pages of offers to load.
        :raises ProductsError: If the value is no ASIN or product URL of the site, or the first page cannot be
            loaded or read. Later pages that cannot be read are listed in :attr:`ProductOffers.parse_errors`.
        """
        if pages < 1:
            raise ProductsError("At least one page of offers must be loaded.")
        asin = self.asin_of(asin_or_url)
        filters = list(dict.fromkeys(filters))
        first, errors = self._load_offers_page(self._offers_url(asin, filters, 1), 1)
        if first is None:
            raise self._first_page_error(errors)
        result = ProductOffers(
            asin=asin, url=first.url, title=first.title, filters=filters, total_offers=first.total_offers
        )
        page: OffersPage | None = first
        while page is not None:
            result.pages += 1
            result.offers.extend(offer for offer in page.offers if not (filters and offer.featured))
            listed = sum(1 for offer in result.offers if not offer.featured)
            complete = result.total_offers is not None and listed >= result.total_offers
            if result.pages >= pages or not page.offers or complete:
                break
            number = result.pages + 1
            page, page_errors = self._load_later_offers_page(self._offers_url(asin, filters, number), number)
            result.parse_errors.extend(page_errors)
        return result

    def reviews(self, asin_or_url: str, filters: ReviewFilters | None = None, pages: int = 1) -> ProductReviews:
        """The reviews of a product, by its ASIN or the URL of its page on the session's site.

        Amazon only shows them to a signed-in session. A page lists ten reviews, and a button on it loads the next
        ten: it posts a form, the one request of this client that is no ``GET``, see
        :data:`~amazon_products.pages.READ_ONLY_FORMS`. On sites whose page builds its reviews from JSON, such as
        amazon.es, the next ten are loaded as JSON with a ``GET``.

        :param filters: The filters and the order of the reviews.
        :param pages: The most pages of reviews to load.
        :raises SessionExpiredError: If the session is not signed in.
        :raises ProductsError: If the value is no ASIN or product URL of the site, or the first page cannot be
            loaded or read. Later pages that cannot be read are listed in :attr:`ProductReviews.parse_errors`.
        """
        if pages < 1:
            raise ProductsError("At least one page of reviews must be loaded.")
        asin = self.asin_of(asin_or_url)
        filters = filters or ReviewFilters()
        parse = partial(parse_reviews_page, locale=self.locale)
        first, errors = self.loader.load_page(rq.reviews_url(self.base_url, asin, filters), "reviews_1", parse)
        if first is None:
            raise self._first_page_error(errors)
        result = ProductReviews(
            asin=asin,
            url=first.url,
            title=first.title,
            filters=filters,
            rating=first.rating,
            rating_count=first.rating_count,
            review_count=first.review_count,
            rating_histogram=first.rating_histogram,
            reviews=first.reviews,
            pages=1,
        )
        if pages > 1:
            load_later_reviews(self.loader, self.locale, result, first, pages)
        return result

    def seller(self, seller_id_or_url: str) -> Seller:
        """The profile of a seller, by its ID or a URL of the session's site with its ID, e.g. of its profile.

        :raises ProductsError: If the value is no seller ID or such URL, or the page cannot be loaded or read.
            :class:`~amazon_products.exceptions.NotFoundError` if the seller does not exist.
        """
        seller_id = self.seller_id_of(seller_id_or_url)
        url = f"{self.base_url}/sp?{urlencode({'seller': seller_id})}"

        def parse(soup: BeautifulSoup, url: str) -> Seller:
            return parse_seller_page(soup, url, seller_id, self.locale)

        seller, errors = self.loader.load_page(url, "seller", parse)
        if seller is None:
            raise self._first_page_error(errors)
        return seller

    def seller_id_of(self, seller_id_or_url: str) -> str:
        """The ID of a seller, given as ID or as a URL of the session's site with the ID, e.g. of its profile.

        :raises ProductsError: If the value is neither.
        """
        value = seller_id_or_url.strip()
        if SELLER_ID.fullmatch(value):
            return value
        seller_id = parse_qs(self._site_url(value, "seller ID or URL").query).get("seller", [""])[0]
        if not SELLER_ID.fullmatch(seller_id):
            raise ProductsError(f"{seller_id_or_url!r} is no seller ID or URL.")
        return seller_id

    def asin_of(self, asin_or_url: str) -> str:
        """The ASIN of a product, given as ASIN or as the URL of its page on the session's site.

        :raises ProductsError: If the value is neither.
        """
        value = asin_or_url.strip()
        if ASIN.fullmatch(value.upper()):
            return value.upper()
        match = PRODUCT_PATH_ASIN.search(self._site_url(value, "ASIN or product URL").path)
        if match is None:
            raise ProductsError(f"{asin_or_url!r} is no product URL.")
        return match.group("asin")

    def _site_url(self, value: str, expected: str) -> ParseResult:
        """``value`` parsed as a URL of the session's site.

        :raises ProductsError: If it is no URL of the site.
        """
        parsed = urlparse(value)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ProductsError(f"{value!r} is no {expected}.")
        if parsed.netloc != urlparse(self.base_url).netloc:
            raise ProductsError(f"{value!r} is not a page of {self.base_url}, the site of the session.")
        return parsed

    def _offers_url(self, asin: str, filters: list[OfferFilter], number: int) -> str:
        parameters = {"asin": asin, "pageno": str(number)}
        if filters:
            # As the page sends them, e.g. {"all":true,"usedLikeNew":true}
            choices = {"all": True} | {item.value: True for item in filters}
            parameters["filters"] = json.dumps(choices, separators=(",", ":"))
        return f"{self.base_url}/gp/product/ajax/aodAjaxMain?{urlencode(parameters)}"

    def _load_offers_page(self, url: str, number: int) -> tuple[OffersPage | None, list[ParseError]]:
        def parse(soup: BeautifulSoup, url: str) -> OffersPage:
            return parse_offers_page(soup, url, self.locale)

        return self.loader.load_page(url, f"offers_{number}", parse)

    def _load_later_offers_page(self, url: str, number: int) -> tuple[OffersPage | None, list[ParseError]]:
        """Load a page of offers after the first. A missing page ends the offers with those loaded so far."""
        try:
            return self._load_offers_page(url, number)
        except NotFoundError as e:
            return None, [ParseError(url=url, message=str(e))]

    def _refinements(self, query: SearchQuery) -> list[str]:
        """The ``rh`` values of ``query``, with its named filters resolved through the results pages."""
        fixed = q.fixed_refinements(query)
        pending = q.named_filters(query, self.locale)
        resolved: dict[q.NamedFilter, str] = {}
        groups: list[FilterGroup] = []
        for _ in range(MAX_RESOLVE_ROUNDS):
            if not pending:
                break
            groups = self._first_page(query, fixed + list(resolved.values())).filters
            found = {named: value for named in pending if (value := q.resolve(named, groups)) is not None}
            if not found:
                break
            resolved.update(found)
            pending = [named for named in pending if named not in found]
        return fixed + list(self._with_fallbacks(resolved, pending, groups).values())

    @staticmethod
    def _with_fallbacks(
        resolved: dict[q.NamedFilter, str], pending: list[q.NamedFilter], groups: list[FilterGroup]
    ) -> dict[q.NamedFilter, str]:
        """The resolved values, and the fallbacks of the ``pending`` filters.

        :raises FilterError: If a pending filter has no fallback.
        """
        fallbacks: dict[q.NamedFilter, str] = {}
        for named in pending:
            if named.fallback is None:
                raise q.unresolved_error(named, groups)
            logger.info(f"The results page does not list {named.name}, filtering by {named.fallback} instead.")
            fallbacks[named] = named.fallback
        if not fallbacks:
            return resolved
        # Filters of different keys must all match. So the filters with a fallback (the brands) use it all, so that
        # they stay alternatives of the same key.
        return {named: named.fallback or value for named, value in resolved.items()} | fallbacks

    def _first_page(self, query: SearchQuery, refinements: list[str]) -> SearchPage:
        url = q.search_url(self.base_url, query, refinements)
        page, errors = self._load_search_page(url, 1)
        if page is None:
            raise self._first_page_error(errors)
        return page

    def _load_later_page(self, url: str, number: int) -> tuple[SearchPage | None, list[ParseError]]:
        """Load a results page after the first. A missing page ends the search with the pages loaded so far."""
        try:
            return self._load_search_page(url, number)
        except NotFoundError as e:
            return None, [ParseError(url=url, message=str(e))]

    def _load_search_page(self, url: str, number: int) -> tuple[SearchPage | None, list[ParseError]]:
        parse = partial(self._parse_search_page, number=number)
        return self.loader.load_page(url, f"search_{number}", parse)

    def _parse_search_page(self, soup: BeautifulSoup, url: str, number: int) -> SearchPage:
        return parse_search_page(soup, url, number, self.base_url, self.locale)

    @staticmethod
    def _first_page_error(errors: list[ParseError]) -> ProductsError:
        error = errors[0]
        saved = f", page saved to {error.html_path}" if error.html_path else ""
        return ProductsError(f"{error.message} (page: {error.url}{saved})")
