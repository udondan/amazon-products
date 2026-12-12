"""Load the pages of reviews after the first, as its button does: each by posting a form, see
:data:`~amazon_products.pages.READ_ONLY_FORMS`."""

from functools import partial

from amazon_products import review_query as rq
from amazon_products.exceptions import NotFoundError
from amazon_products.locales.base import ProductsLocale
from amazon_products.models import ParseError, ProductReviews, ReviewsPage
from amazon_products.pages import PageLoader
from amazon_products.parse.reviews import parse_reviews_stream
from amazon_products.parse.selectors import REVIEWS_STATE


def load_later_reviews(
    loader: PageLoader, locale: ProductsLocale, result: ProductReviews, first: ReviewsPage, pages: int
) -> None:
    """Add the reviews of the pages after ``first`` to ``result``, until ``pages`` or the last page.

    A page that cannot be loaded or read ends the reviews with a :class:`ParseError` in ``result``.
    """
    paging = first.paging
    if paging is not None and (first.csrf_token is None or first.ajax_path is None):
        message = "The page has no token to load the next page of reviews with"
        result.parse_errors.append(ParseError(url=first.url, message=message, selector=REVIEWS_STATE))
        return
    # The page's script sends its token, and the page as the one the request comes from
    headers = {"anti-csrftoken-a2z": first.csrf_token or "", "Referer": first.url}
    parse = partial(parse_reviews_stream, locale=locale)
    while paging is not None and result.pages < pages:
        url = rq.next_page_url(loader.base_url, first.ajax_path or "", paging)
        form = rq.next_page_form(result.asin, result.filters, paging)
        try:
            page, errors = loader.load_form(url, form, headers, f"reviews_{result.pages + 1}", parse)
        except NotFoundError as e:
            page, errors = None, [ParseError(url=url, message=str(e))]
        result.parse_errors.extend(errors)
        if page is None:
            return
        result.pages += 1
        known = {review.id for review in result.reviews}
        result.reviews.extend(review for review in page.reviews if review.id not in known)
        paging = page.paging
