"""The requests of the reviews of a product: the URL of the first page, and the form that loads each next page."""

from urllib.parse import urlencode

from amazon_products.models import ReviewFilters, ReviewsPaging

#: The version of the data that :mod:`amazon_products.parse.review_data` reads, as the script of the page requests it.
DATA_VERSION = {"arpContractVersion": "13", "arpMobileDetails": "1"}


def review_parameters(filters: ReviewFilters) -> dict[str, str]:
    """The filters and the order as the page sends them, empty if not set."""
    return {
        "sortBy": filters.sort.value if filters.sort else "",
        "reviewerType": "avp_only_reviews" if filters.verified else "",
        "formatType": "current_format" if filters.current_format else "",
        "mediaType": "media_reviews_only" if filters.media else "",
        "filterByStar": filters.stars.value if filters.stars else "",
        "filterByKeyword": (filters.keywords or "").strip(),
    }


def reviews_url(base_url: str, asin: str, filters: ReviewFilters) -> str:
    """The URL of the first page of the reviews of a product, with the filters that are set."""
    parameters = {name: value for name, value in review_parameters(filters).items() if value}
    query = f"?{urlencode(parameters)}" if parameters else ""
    return f"{base_url}/product-reviews/{asin}{query}"


def next_page_url(base_url: str, ajax_path: str, paging: ReviewsPaging) -> str:
    """The URL the button to the next page posts to, e.g. ``…/reviews/get/ref=cm_cr_arp_d_paging_btm_2``."""
    return f"{base_url}{ajax_path}ref={paging.reftag}"


def next_data_url(base_url: str, path: str) -> str:
    """The URL the page that builds its reviews from JSON requests its next page from, with the version of the data."""
    return f"{base_url}{path}&{urlencode(DATA_VERSION)}"


def next_page_form(asin: str, filters: ReviewFilters, paging: ReviewsPaging) -> dict[str, str]:
    """The form the button to the next page posts, as the page's script sends it."""
    return {
        **review_parameters(filters),
        "filterByAge": "",
        "filterByLanguage": "",
        "shouldAppend": "true",
        "deviceType": "desktop",
        "canShowIntHeader": "true",
        "reftag": paging.reftag,
        "pageSize": "10",
        "asin": asin,
        "scope": "reviewsAjax1",
        "pageNumber": paging.page_number,
        "nextPageToken": paging.next_page_token,
    }
