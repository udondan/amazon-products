"""The plain-text output of the offers of a product and of a seller, for people. Scripts use ``--json``."""

from amazon_products.models import Offer, ProductOffers, Seller, SellerFeedback
from amazon_products.product_text import notes, section
from amazon_products.text import format_money


def format_offers(offers: ProductOffers) -> str:
    """The product, then each offer in a block: price, condition, seller and delivery."""
    shown = sum(1 for offer in offers.offers if not offer.featured)
    count = shown if offers.total_offers is None else offers.total_offers
    total = f"{shown} of {count}" if offers.total_offers is not None else str(shown)
    total += " offer" if count == 1 else " offers"
    filters = ", ".join(item.value for item in offers.filters)
    heading = [
        offers.title,
        notes(offers.asin, total, f"filters: {filters}" if filters else None),
    ]
    blocks = ["\n".join(line for line in heading if line), *(_offer(offer) for offer in offers.offers)]
    return "\n\n".join(blocks)


def _offer(offer: Offer) -> str:
    prices = [format_money(offer.price) or "no price"]
    if (shipping := format_money(offer.shipping)) is not None:
        prices.append(f"+ {shipping} shipping")
    if (list_price := format_money(offer.list_price)) is not None:
        prices.append(f"List: {list_price}")
    if (unit_price := format_money(offer.unit_price)) is not None:
        prices.append(f"({unit_price}/{offer.unit})" if offer.unit else f"({unit_price})")
    seller = offer.seller_name
    if seller and offer.seller_id:
        seller += f" ({offer.seller_id})"
    rating = f"{offer.seller_rating}★" if offer.seller_rating is not None else None
    count = f"{offer.seller_rating_count:,} ratings" if offer.seller_rating_count is not None else None
    positive = (
        f"{offer.seller_positive_percent}% positive ({offer.seller_positive_period})"
        if offer.seller_positive_percent is not None
        else None
    )
    lines = [
        notes(offer.condition, "Prime" if offer.prime else None),
        offer.condition_comment,
        notes(f"Sold by {seller}" if seller else None, rating, count, positive),
        f"Ships from {offer.ships_from}" if offer.ships_from else None,
        offer.delivery,
        *offer.promotions,
    ]
    heading = ("Featured offer: " if offer.featured else "Offer: ") + "  ".join(prices)
    return "\n".join([heading, *(f"  {line}" for line in lines if line)])


def format_seller(seller: Seller) -> str:
    """A seller in sections: overview, ratings, business details and the latest feedback."""
    overview = [
        seller.name,
        notes(seller.id, seller.url),
        notes(
            f"{seller.rating}★" if seller.rating is not None else None,
            f"{seller.positive_percent}% positive" if seller.positive_percent is not None else None,
            f"{seller.rating_count:,} ratings in 12 months" if seller.rating_count is not None else None,
        ),
    ]
    ratings = [
        notes(
            rating.period,
            f"{rating.rating}★" if rating.rating is not None else None,
            f"{rating.count:,} ratings" if rating.count is not None else None,
        )
        or ""
        for rating in seller.ratings
    ]
    if seller.rating_histogram:
        shares = sorted(seller.rating_histogram.items(), reverse=True)
        ratings.append("  ".join(f"{stars}★ {share}%" for stars, share in shares))
    details = [f"{name}: {value}" for name, value in seller.business_details.items()]
    if seller.business_address:
        details.append("Address: " + ", ".join(seller.business_address))
    if seller.customer_service_phone:
        details.append(f"Customer service: {seller.customer_service_phone}")
    sections = [
        "\n".join(line for line in overview if line),
        section("Ratings", ratings),
        section("Business", details),
        *(_feedback(feedback) for feedback in seller.feedback),
    ]
    return "\n\n".join(block for block in sections if block)


def _feedback(feedback: SellerFeedback) -> str:
    stars = f"{feedback.rating}★" if feedback.rating is not None else None
    date = feedback.date.isoformat() if feedback.date else None
    lines = [
        notes(feedback.author, date),
        feedback.text,
        feedback.amazon_message,
        f"Response: {feedback.response}" if feedback.response else None,
    ]
    return "\n".join([f"Feedback: {stars or ''}".rstrip(), *(f"  {line}" for line in lines if line)])
