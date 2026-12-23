"""Load the pages of reviews after the first, as its button does: by posting a form, see
:data:`~amazon_products.pages.READ_ONLY_FORMS`, or on the page that builds its reviews from JSON with a ``GET``."""

from functools import partial

from amazon_products import review_query as rq
from amazon_products.exceptions import NotFoundError
from amazon_products.locales.base import ProductsLocale
from amazon_products.models import ParseError, ProductReviews, ReviewsPage
from amazon_products.pages import PageLoader
from amazon_products.parse.review_data import parse_reviews_data
from amazon_products.parse.reviews import parse_reviews_stream
from amazon_products.parse.selectors import REVIEWS_HOST_DATA, REVIEWS_STATE

#: The type of the later pages of the page that builds its reviews from JSON
DATA_TYPE = "application/vnd.customer-reviews.react+json"


def load_later_reviews(
    loader: PageLoader, locale: ProductsLocale, result: ProductReviews, first: ReviewsPage, pages: int
) -> None:
    """Add the reviews of the pages after ``first`` to ``result``, until ``pages`` or the last page.

    A page that cannot be loaded or read ends the reviews with a :class:`ParseError` in ``result``.
    """
    if first.next_path is None and first.paging is None:
        return
    if first.csrf_token is None or (first.next_path is None and first.ajax_path is None):
        message = "The page has no token to load the next page of reviews with"
        selector = REVIEWS_STATE if first.next_path is None else REVIEWS_HOST_DATA
        result.parse_errors.append(ParseError(url=first.url, message=message, selector=selector))
        return
    page = first
    while result.pages < pages and (page.next_path is not None or page.paging is not None):
        loaded, errors = _load_next(loader, locale, result, first, page)
        result.parse_errors.extend(errors)
        if loaded is None:
            return
        page = loaded
        result.pages += 1
        known = {review.id for review in result.reviews}
        result.reviews.extend(review for review in page.reviews if review.id not in known)


def _load_next(
    loader: PageLoader, locale: ProductsLocale, result: ProductReviews, first: ReviewsPage, page: ReviewsPage
) -> tuple[ReviewsPage | None, list[ParseError]]:
    """Load the page after ``page``."""
    name = f"reviews_{result.pages + 1}"
    # The page's script sends its token, and the page as the one the request comes from
    headers = {"anti-csrftoken-a2z": page.csrf_token or first.csrf_token or "", "Referer": first.url}
    if page.paging is not None:
        url = rq.next_page_url(loader.base_url, first.ajax_path or "", page.paging)
        form = rq.next_page_form(result.asin, result.filters, page.paging)
        load = partial(loader.load_form, url, form, headers, name, partial(parse_reviews_stream, locale=locale))
    else:
        url = rq.next_data_url(loader.base_url, page.next_path or "")
        parse = partial(parse_reviews_data, locale=locale)
        load = partial(loader.load_data, url, headers | {"Accept": DATA_TYPE}, name, parse)
    try:
        return load()
    except NotFoundError as e:
        return None, [ParseError(url=url, message=str(e))]
