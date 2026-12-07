"""The plain-text output of the reviews of a product, for people. Scripts use ``--json``."""

from amazon_products.models import ProductReviews, ReviewFilters
from amazon_products.product_text import format_review, notes


def format_reviews(reviews: ProductReviews) -> str:
    """The product with its ratings, then each review in a block."""
    shown = len(reviews.reviews)
    count = shown if reviews.review_count is None else reviews.review_count
    total = f"{shown} of {count:,}" if reviews.review_count is not None else str(shown)
    total += " review" if count == 1 else " reviews"
    filters = describe_filters(reviews.filters)
    heading = [
        reviews.title,
        notes(reviews.asin, total, f"filters: {filters}" if filters else None),
        _ratings(reviews),
    ]
    blocks = ["\n".join(line for line in heading if line), *(format_review(review) for review in reviews.reviews)]
    return "\n\n".join(blocks)


def describe_filters(filters: ReviewFilters) -> str:
    """The filters and the order that are set, e.g. ``recent, critical, verified``."""
    parts = [
        filters.sort.value if filters.sort else None,
        filters.stars.value if filters.stars else None,
        "verified" if filters.verified else None,
        "media" if filters.media else None,
        "current format" if filters.current_format else None,
        f"search {filters.keywords!r}" if filters.keywords else None,
    ]
    return ", ".join(part for part in parts if part)


def _ratings(reviews: ProductReviews) -> str | None:
    if reviews.rating is None:
        return None
    count = f" ({reviews.rating_count:,} ratings)" if reviews.rating_count is not None else ""
    shares = sorted(reviews.rating_histogram.items(), reverse=True)
    histogram = "  ".join(f"{stars}★ {share}%" for stars, share in shares)
    return f"{reviews.rating}★{count}" + (f"  {histogram}" if histogram else "")
