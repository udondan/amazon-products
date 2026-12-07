import datetime
from decimal import Decimal

from amazon_products.models import (
    Money,
    Offer,
    OfferFilter,
    ProductOffers,
    Seller,
    SellerFeedback,
    SellerRating,
)
from amazon_products.seller_text import format_offers, format_seller

URL = "https://www.amazon.de/gp/product/ajax/aodAjaxMain?asin=B000000001&pageno=1"


def eur(amount: str) -> Money:
    return Money(Decimal(amount), "EUR")


def test_format_offers_full() -> None:
    offers = ProductOffers(
        asin="B000000001",
        url=URL,
        title="A book",
        filters=[OfferFilter.USED_LIKE_NEW, OfferFilter.PRIME],
        total_offers=51,
        offers=[
            Offer(
                price=eur("16.89"),
                list_price=eur("25.03"),
                shipping=eur("0"),
                unit_price=eur("8.45"),
                unit="count",
                condition="Used - Like New",
                condition_comment="Unread.",
                seller_name="Books Ltd",
                seller_id="A1B2C3D4E5F6G7",
                seller_rating=Decimal("4.5"),
                seller_rating_count=1234,
                seller_positive_percent=96,
                seller_positive_period="last 12 months",
                ships_from="Amazon",
                delivery="FREE delivery Tomorrow",
                prime=True,
                promotions=["Buy 4, save 5%"],
            ),
            Offer(price=eur("1.00"), unit_price=eur("0.50")),
        ],
    )
    assert format_offers(offers) == (
        "A book\n"
        "B000000001 · 2 of 51 offers · filters: usedLikeNew, primeEligible\n"
        "\n"
        "Offer: 16.89 EUR  + 0 EUR shipping  List: 25.03 EUR  (8.45 EUR/count)\n"
        "  Used - Like New · Prime\n"
        "  Unread.\n"
        "  Sold by Books Ltd (A1B2C3D4E5F6G7) · 4.5★ · 1,234 ratings · 96% positive (last 12 months)\n"
        "  Ships from Amazon\n"
        "  FREE delivery Tomorrow\n"
        "  Buy 4, save 5%\n"
        "\n"
        "Offer: 1.00 EUR  (0.50 EUR)"
    )


def test_format_offers_partial() -> None:
    offers = ProductOffers(
        asin="B000000001",
        url=URL,
        offers=[Offer(featured=True, seller_name="Amazon"), Offer()],
    )
    assert format_offers(offers) == (
        "B000000001 · 1 offer\n\nFeatured offer: no price\n  Sold by Amazon\n\nOffer: no price"
    )


def test_format_seller_full() -> None:
    seller = Seller(
        id="A1B2C3D4E5F6G7",
        url="https://www.amazon.de/sp?seller=A1B2C3D4E5F6G7",
        name="Example Seller",
        rating=Decimal("4.9"),
        positive_percent=99,
        rating_count=10217,
        ratings=[SellerRating("30 days", Decimal("4.8"), 1048), SellerRating("lifetime")],
        rating_histogram={1: 1, 5: 94, 4: 5},
        customer_service_phone="+00 000000000",
        business_details={"Business Name": "Example Ltd"},
        business_address=["1 Example Street", "London"],
        feedback=[
            SellerFeedback(
                rating=2,
                text="Slow.",
                author="Customer 1",
                date=datetime.date(2026, 12, 7),
                amazon_message="Fulfilled by Amazon.",
                response="Sorry.",
            ),
            SellerFeedback(),
        ],
    )
    assert format_seller(seller) == (
        "Example Seller\n"
        "A1B2C3D4E5F6G7 · https://www.amazon.de/sp?seller=A1B2C3D4E5F6G7\n"
        "4.9★ · 99% positive · 10,217 ratings in 12 months\n"
        "\n"
        "Ratings:\n"
        "  30 days · 4.8★ · 1,048 ratings\n"
        "  lifetime\n"
        "  5★ 94%  4★ 5%  1★ 1%\n"
        "\n"
        "Business:\n"
        "  Business Name: Example Ltd\n"
        "  Address: 1 Example Street, London\n"
        "  Customer service: +00 000000000\n"
        "\n"
        "Feedback: 2★\n"
        "  Customer 1 · 2026-12-07\n"
        "  Slow.\n"
        "  Fulfilled by Amazon.\n"
        "  Response: Sorry.\n"
        "\n"
        "Feedback:"
    )


def test_format_seller_partial() -> None:
    seller = Seller(id="A1B2C3D4E5F6G7", url="https://www.amazon.de/sp?seller=A1B2C3D4E5F6G7", name="Example")
    assert format_seller(seller) == "Example\nA1B2C3D4E5F6G7 · https://www.amazon.de/sp?seller=A1B2C3D4E5F6G7"
