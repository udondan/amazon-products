"""The options of the commands, shared by the CLI and the MCP server, and the messages of their errors."""

from collections.abc import Iterable, Mapping
from decimal import Decimal
from typing import Any

from amazonauth.exception import AmazonAuthError

from amazon_products.exceptions import BotChallengeError, ProductsError, SessionExpiredError
from amazon_products.models import (
    Condition,
    OfferFilter,
    ParseError,
    ReviewFilters,
    ReviewSort,
    ReviewStars,
    SearchQuery,
    Sort,
)

#: The names of the sort orders of a search.
SORTS = {
    "relevance": Sort.RELEVANCE,
    "price-asc": Sort.PRICE_ASC,
    "price-desc": Sort.PRICE_DESC,
    "rating": Sort.RATING,
    "newest": Sort.NEWEST,
    "bestsellers": Sort.BESTSELLERS,
}

#: The names of the conditions of offers.
OFFER_CONDITIONS = {
    "new": OfferFilter.NEW,
    "used": OfferFilter.USED,
    "like-new": OfferFilter.USED_LIKE_NEW,
    "very-good": OfferFilter.USED_VERY_GOOD,
    "good": OfferFilter.USED_GOOD,
    "acceptable": OfferFilter.USED_ACCEPTABLE,
    "collectible": OfferFilter.COLLECTIBLE,
}

#: The names of the stars of reviews.
REVIEW_STARS = {
    "5": ReviewStars.FIVE,
    "4": ReviewStars.FOUR,
    "3": ReviewStars.THREE,
    "2": ReviewStars.TWO,
    "1": ReviewStars.ONE,
    "positive": ReviewStars.POSITIVE,
    "critical": ReviewStars.CRITICAL,
}


class FilterSyntaxError(ValueError):
    """A filter that is not ``GROUP=LABEL``."""


def parse_filter(value: str) -> tuple[str, str]:
    """The group and label of a filter given as ``GROUP=LABEL``."""
    group, separator, label = value.partition("=")
    if not separator or not group.strip() or not label.strip():
        raise FilterSyntaxError(f"{value!r} is not GROUP=LABEL, e.g. 'Brands=Anker'.")
    return group.strip(), label.strip()


def _decimal(value: float | None) -> Decimal | None:
    return Decimal(str(value)) if value is not None else None


def build_query(options: Mapping[str, Any]) -> SearchQuery:
    """The query of a search, from the options as the commands take them, by name. Other options are ignored."""
    return SearchQuery(
        keywords=options["keywords"],
        category=options.get("category"),
        node=options.get("node"),
        min_price=_decimal(options.get("min_price")),
        max_price=_decimal(options.get("max_price")),
        brands=list(options.get("brands") or ()),
        min_rating=options.get("min_rating"),
        prime=bool(options.get("prime")),
        condition=Condition(options["condition"]) if options.get("condition") else None,
        deals=bool(options.get("deals")),
        sellers=list(options.get("sellers") or ()),
        filters=[parse_filter(value) for value in options.get("filters") or ()],
        refinements=list(options.get("refinements") or ()),
        sort=SORTS[options["sort"]] if options.get("sort") else None,
    )


def offer_filters(conditions: Iterable[str], prime: bool, free_shipping: bool) -> list[OfferFilter]:
    """The filters of the offers of a product."""
    chosen = [OFFER_CONDITIONS[condition] for condition in conditions]
    if prime:
        chosen.append(OfferFilter.PRIME)
    if free_shipping:
        chosen.append(OfferFilter.FREE_SHIPPING)
    return chosen


def review_filters(options: Mapping[str, Any]) -> ReviewFilters:
    """The filters of the reviews of a product, from the options as the reviews command takes them, by name."""
    sort, stars = options.get("sort"), options.get("stars")
    return ReviewFilters(
        sort=ReviewSort(sort) if sort else None,
        stars=REVIEW_STARS[stars] if stars else None,
        verified=bool(options.get("verified")),
        media=bool(options.get("media")),
        current_format=bool(options.get("current_format")),
        keywords=options.get("keywords"),
    )


def command(domain: str | None, name: str) -> str:
    """The command line of the CLI command ``name``, for the given domain."""
    option = f" --domain {domain}" if domain else ""
    return f"amazon-products{option} {name}"


def error_message(error: ProductsError | AmazonAuthError, domain: str | None) -> str:
    """The message of an error, with what to do about it."""
    if isinstance(error, SessionExpiredError):
        return f"{error} Sign in again with:\n  {command(domain, 'logout')}\n  {command(domain, 'login')}"
    if isinstance(error, BotChallengeError):
        return (
            f"{error} Amazon lets the requests of a signed-in session pass, sign in with:\n"
            f"  {command(domain, 'login')}\n"
            "If you are signed in already, wait a while before trying again."
        )
    return str(error)


def partial_messages(errors: list[ParseError]) -> list[str]:
    """The lines that report the pages that could not be read, so the result is incomplete."""
    if not errors:
        return []
    lines = []
    for error in errors:
        saved = f", page saved to {error.html_path}" if error.html_path else ""
        lines.append(f"Error: {error.message} (page: {error.url}){saved}")
    lines.append("The result is incomplete, see parse_errors.")
    return lines
