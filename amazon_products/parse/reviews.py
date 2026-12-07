"""Customer reviews."""

from bs4 import BeautifulSoup

from amazon_products.locales.base import ProductsLocale
from amazon_products.models import ProductReview
from amazon_products.parse import selectors
from amazon_products.parse.util import attr_of, spoken_text_of, text_of


def parse_reviews(soup: BeautifulSoup, locale: ProductsLocale) -> list[ProductReview]:
    """The reviews of a page, each once."""
    reviews: list[ProductReview] = []
    for tag in soup.select(selectors.PRODUCT_REVIEW):
        review_id = attr_of(tag, "id")
        if review_id is None or any(review.id == review_id for review in reviews):
            continue
        rating = locale.parse_rating(text_of(tag.select_one(selectors.PRODUCT_REVIEW_RATING)))
        country, date = locale.parse_review_date(text_of(tag.select_one(selectors.PRODUCT_REVIEW_DATE)))
        reviews.append(
            ProductReview(
                id=review_id,
                rating=int(rating) if rating is not None else None,
                title=text_of(tag.select_one(selectors.PRODUCT_REVIEW_TITLE)),
                author=text_of(tag.select_one(selectors.PRODUCT_REVIEW_AUTHOR)),
                date=date,
                country=country,
                variant=text_of(tag.select_one(selectors.PRODUCT_REVIEW_VARIANT)),
                verified_purchase=tag.select_one(selectors.PRODUCT_REVIEW_VERIFIED) is not None,
                text=spoken_text_of(tag.select_one(selectors.PRODUCT_REVIEW_TEXT)),
                helpful_count=locale.parse_helpful_count(text_of(tag.select_one(selectors.PRODUCT_REVIEW_HELPFUL))),
            )
        )
    return reviews
