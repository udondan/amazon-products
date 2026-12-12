import datetime
from decimal import Decimal

from amazon_products.models import ProductReview, ProductReviews, ReviewFilters, ReviewSort, ReviewStars
from amazon_products.review_text import describe_filters, format_reviews

URL = "https://www.amazon.de/product-reviews/B000000001"


def test_format_reviews_full() -> None:
    reviews = ProductReviews(
        asin="B000000001",
        url=URL,
        title="A cable",
        filters=ReviewFilters(sort=ReviewSort.RECENT, stars=ReviewStars.CRITICAL, verified=True, keywords="short"),
        rating=Decimal("4.5"),
        rating_count=1234,
        review_count=1,
        rating_histogram={5: 80, 1: 20},
        reviews=[
            ProductReview(
                id="R1",
                rating=2,
                title="Too short",
                author="Reviewer 1",
                date=datetime.date(2026, 11, 17),
                country="Germany",
                variant="Colour Name: Black",
                verified_purchase=True,
                text="It does not reach.",
                helpful_count=3,
                images=["https://m.media-amazon.com/images/I/1.jpg"],
            )
        ],
    )
    assert format_reviews(reviews) == (
        "A cable\n"
        "B000000001 · 1 of 1 review · filters: recent, critical, verified, search 'short'\n"
        "4.5★ (1,234 ratings)  5★ 80%  1★ 20%\n"
        "\n"
        "Review: 2★ Too short\n"
        "  Reviewer 1 · Germany · 2026-11-17 · Verified Purchase · 3 found this helpful\n"
        "  Colour Name: Black\n"
        "  It does not reach.\n"
        "  https://m.media-amazon.com/images/I/1.jpg"
    )


def test_format_reviews_minimal() -> None:
    reviews = ProductReviews(asin="B000000001", url=URL, reviews=[ProductReview(id="R1"), ProductReview(id="R2")])
    assert format_reviews(reviews) == "B000000001 · 2 reviews\n\nReview:\n\nReview:"


def test_format_reviews_rating_only() -> None:
    reviews = ProductReviews(asin="B000000001", url=URL, rating=Decimal("5"), review_count=0)
    assert format_reviews(reviews) == "B000000001 · 0 of 0 reviews\n5★"


def test_describe_filters() -> None:
    assert describe_filters(ReviewFilters()) == ""
    assert describe_filters(ReviewFilters(media=True, current_format=True)) == "media, current format"
