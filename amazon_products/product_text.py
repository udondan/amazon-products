"""The plain-text output of a product, for people. Scripts use ``--json``."""

from amazon_products.models import Product, ProductReview, Variation
from amazon_products.text import format_money


def format_product(product: Product) -> str:
    """A product in sections: overview, offer, ratings, variations, features, details and reviews."""
    sections = [
        _product_overview(product),
        _product_offer(product),
        _product_ratings(product),
        *(_variation(variation) for variation in product.variations),
        _list("About this item", product.features),
        section("Description", [product.description] if product.description else []),
        _product_details(product),
        _list("Images", product.images),
        *(format_review(review) for review in product.reviews),
    ]
    return "\n\n".join(block for block in sections if block)


def section(title: str, lines: list[str]) -> str:
    return "\n".join([f"{title}:", *(f"  {line}" for line in lines)]) if lines else ""


def _list(title: str, items: list[str]) -> str:
    return section(title, [f"- {item}" for item in items])


def notes(*parts: str | None) -> str | None:
    return " · ".join(part for part in parts if part) or None


def _product_overview(product: Product) -> str:
    lines = [product.title, notes(product.asin, product.brand, product.url)]
    if product.breadcrumbs:
        lines.append(" > ".join(breadcrumb.name for breadcrumb in product.breadcrumbs))
    return "\n".join(line for line in lines if line)


def _product_offer(product: Product) -> str:
    prices = []
    if (price := format_money(product.price)) is not None:
        prices.append(price)
    if (list_price := format_money(product.list_price)) is not None:
        savings = f" (-{product.savings_percent}%)" if product.savings_percent is not None else ""
        prices.append(f"{product.list_price_label or 'List'}: {list_price}{savings}")
    if (unit_price := format_money(product.unit_price)) is not None:
        prices.append(f"({unit_price}/{product.unit})" if product.unit else f"({unit_price})")
    seller = f"Sold by {product.sold_by}" if product.sold_by else None
    if seller and product.seller_id:
        seller += f" ({product.seller_id})"
    lines = [
        "  ".join(prices),
        notes(product.deal, product.coupon, *product.promotions),
        notes(product.availability, product.delivery, product.fastest_delivery),
        notes(seller, f"ships from {product.ships_from}" if product.ships_from else None),
        product.other_offers,
    ]
    return section("Offer", [line for line in lines if line])


def _product_ratings(product: Product) -> str:
    lines = []
    if product.rating is not None:
        count = f" ({product.rating_count:,})" if product.rating_count is not None else ""
        shares = sorted(product.rating_histogram.items(), reverse=True)
        histogram = "  ".join(f"{stars}★ {share}%" for stars, share in shares)
        lines.append(f"{product.rating}★{count}" + (f"  {histogram}" if histogram else ""))
    if badges := notes(*product.badges, product.bought_past_month):
        lines.append(badges)
    return section("Ratings", lines)


def _variation(variation: Variation) -> str:
    lines = [
        f"[{'x' if option.selected else ' '}] {option.asin}  {option.label}"
        + ("" if option.available else " (unavailable)")
        for option in variation.options
    ]
    return section(variation.name, lines)


def _product_details(product: Product) -> str:
    lines = [f"{name}: {value}" for name, value in product.details.items()]
    if product.best_sellers_rank:
        ranks = ", ".join(f"#{rank.rank:,} in {rank.category}" for rank in product.best_sellers_rank)
        lines.append(f"Best Sellers Rank: {ranks}")
    return section("Details", lines)


def format_review(review: ProductReview) -> str:
    """A review in a block: stars and title, then author, date and votes, the variant, the text and the pictures."""
    stars = f"{review.rating}★ " if review.rating is not None else ""
    helpful = f"{review.helpful_count} found this helpful" if review.helpful_count else None
    date = review.date.isoformat() if review.date else None
    verified = "Verified Purchase" if review.verified_purchase else None
    lines = [
        notes(review.author, review.country, date, verified, helpful),
        review.variant,
        review.text,
        *review.images,
    ]
    heading = f"Review: {stars}{review.title or ''}".rstrip()
    return "\n".join([heading, *(f"  {line}" for line in lines if line)])
