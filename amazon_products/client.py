"""The client of the library: search Amazon, read its filters and the details of products."""

import logging
import re
from functools import partial
from urllib.parse import urlparse

from amazonauth.session import AmazonSession
from bs4 import BeautifulSoup

from amazon_products import query as q
from amazon_products.exceptions import NotFoundError, ProductsError
from amazon_products.locales import get_locale
from amazon_products.models import (
    FilterGroup,
    ParseError,
    Product,
    SearchFilters,
    SearchPage,
    SearchQuery,
    SearchResult,
    SearchResultItem,
)
from amazon_products.pages import PageLoader
from amazon_products.parse.filters import parse_categories, parse_sorts
from amazon_products.parse.product import parse_product_page
from amazon_products.parse.search import ASIN, parse_search_page

logger = logging.getLogger(__name__)

#: The most rounds of loading a results page to resolve named filters. Some groups (e.g. the brands of a
#: department) only show up after other filters are applied.
MAX_RESOLVE_ROUNDS = 3
#: The ASIN in the path of a product's URL, e.g. ``/Anker-Cable/dp/B0DXDTX47W/ref=sr_1_1``.
PRODUCT_PATH_ASIN = re.compile(r"/(?:dp|gp/product|gp/aw/d)/(?P<asin>[A-Z0-9]{10})(?:[/?]|$)")


class ProductsClient:
    """Search Amazon and read its pages, strictly read-only.

    :param session: A session of amazon-auth. Signed in or not: on some sites (e.g. amazon.de) Amazon's bot
        protection only lets the requests of a signed-in session pass.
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
        self.locale = get_locale(self.base_url)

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

    def asin_of(self, asin_or_url: str) -> str:
        """The ASIN of a product, given as ASIN or as the URL of its page on the session's site.

        :raises ProductsError: If the value is neither.
        """
        value = asin_or_url.strip()
        if ASIN.fullmatch(value.upper()):
            return value.upper()
        parsed = urlparse(value)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ProductsError(f"{asin_or_url!r} is no ASIN or product URL.")
        if parsed.netloc != urlparse(self.base_url).netloc:
            raise ProductsError(f"{asin_or_url!r} is not a page of {self.base_url}, the site of the session.")
        match = PRODUCT_PATH_ASIN.search(parsed.path)
        if match is None:
            raise ProductsError(f"{asin_or_url!r} is no product URL.")
        return match.group("asin")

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
