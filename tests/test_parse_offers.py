from decimal import Decimal

import pytest
from bs4 import BeautifulSoup

from amazon_products.exceptions import CaptchaError, PageStructureError
from amazon_products.locales.base import ProductsLocale
from amazon_products.models import Money, Offer
from amazon_products.parse.offers import parse_offers_page
from tests.conftest import (
    CAPTCHA_PAGE,
    COM_OFFERS,
    COM_OFFERS_FILTERED,
    COM_OFFERS_NONE,
    COM_OFFERS_PAGE_2,
    DE_OFFERS,
    HTML_PARSER,
    soup_of,
)

URL = "https://www.amazon.de/gp/product/ajax/aodAjaxMain?asin=B0DXDTX47W&pageno=1"
ATOMIC_HABITS = "Atomic Habits: An Easy & Proven Way to Build Good Habits & Break Bad Ones"


def eur(amount: str) -> Money:
    return Money(Decimal(amount), "EUR")


def parse_html(body: str, locale: ProductsLocale) -> list[Offer]:
    html = f"<html><body><div id='aod-container'><div id='aod-offer'>{body}</div></div></body></html>"
    return parse_offers_page(BeautifulSoup(html, HTML_PARSER), URL, locale).offers


def test_offers_de(de: ProductsLocale) -> None:
    page = parse_offers_page(soup_of(DE_OFFERS), URL, de)
    assert page.url == URL
    assert page.title is not None
    assert page.title.startswith("Anker 240 W USB C to USB C Cable PD 3.1 [Pack of 2] 1.8 m | USB C Charging Cable")
    assert page.total_offers == 3
    assert [offer.featured for offer in page.offers] == [True, False, False, False]
    assert page.offers[0] == Offer(
        price=eur("12.99"),
        unit_price=eur("6.50"),
        unit="count",
        shipping=eur("0"),
        condition="New",
        seller_name="AnkerDirect DE",
        seller_id="A2PGPJL0BBLHLX",
        seller_rating=Decimal(5),
        seller_rating_count=206117,
        seller_positive_percent=99,
        seller_positive_period="last 12 months",
        ships_from="Amazon",
        delivery="FREE delivery Today 14:00 - 18:00 on qualifying orders over €29. Order within 2 hrs 25 mins",
        prime=True,
        promotions=["Buy 4, save 5%"],
        featured=True,
    )
    assert [(offer.seller_name, offer.price) for offer in page.offers[1:]] == [
        ("DGAW GmbH", eur("19.28")),
        ("TradeFort", eur("19.29")),
        ("Nesk®", eur("19.29")),
    ]
    assert page.offers[3].delivery == "FREE delivery Tomorrow, 8 December. Order within 2 hrs 55 mins"
    assert page.offers[3].seller_rating == Decimal("4.5")


def test_offers_com(com: ProductsLocale) -> None:
    page = parse_offers_page(soup_of(COM_OFFERS), URL, com)
    assert (page.title, page.total_offers, len(page.offers)) == (ATOMIC_HABITS, 51, 11)
    featured = page.offers[0]
    assert featured.featured
    assert (featured.seller_name, featured.seller_id, featured.seller_rating) == ("Amazon.com", None, None)
    assert (featured.price, featured.list_price, featured.shipping) == (eur("16.89"), eur("25.03"), eur("9.07"))
    assert not featured.prime
    used = page.offers[2]
    assert (used.condition, used.price, used.shipping) == ("Used - Good", eur("10.57"), None)
    assert used.condition_comment == (
        "Item in good condition. Textbooks may not include supplemental items i.e. CDs, access codes etc..."
    )
    assert used.delivery == (
        "This item cannot be shipped to your selected delivery location. Please choose a different delivery location."
    )
    assert (used.seller_id, used.seller_rating_count, used.seller_positive_percent) == ("A27EK23NIPUXRO", 645268, 90)
    assert page.offers[5].delivery == "EUR 46.33 delivery January 7 - 28."
    assert page.offers[9].seller_positive_period == "lifetime"


def test_offers_later_page(com: ProductsLocale) -> None:
    """A later page has an empty featured offer, which is left out, and no total."""
    page = parse_offers_page(soup_of(COM_OFFERS_PAGE_2), URL, com)
    assert (page.total_offers, len(page.offers)) == (None, 10)
    assert not any(offer.featured for offer in page.offers)
    assert page.offers[0].seller_name == "Liza Bookworm"
    assert page.offers[0].seller_rating is None


def test_offers_filtered(com: ProductsLocale) -> None:
    page = parse_offers_page(soup_of(COM_OFFERS_FILTERED), URL, com)
    assert (page.total_offers, len(page.offers)) == (8, 9)
    assert page.offers[0].featured
    assert {offer.condition for offer in page.offers[1:]} == {"Used - Like New"}


def test_offers_none(com: ProductsLocale) -> None:
    page = parse_offers_page(soup_of(COM_OFFERS_NONE), URL, com)
    assert page.title is not None
    assert page.title.startswith("Anker USB C to USB C Cable, 60W")
    assert (page.total_offers, page.offers) == (0, [])


def test_offer_unit_price_without_unit(de: ProductsLocale) -> None:
    body = "<span class='apex-priceperunit-value'><span class='a-offscreen'>€6.50</span></span>"
    assert [(offer.unit_price, offer.unit) for offer in parse_html(body, de)] == [(eur("6.50"), None)]


def test_offer_without_anything(de: ProductsLocale) -> None:
    assert parse_html("", de) == [Offer()]


def test_offers_no_page(de: ProductsLocale) -> None:
    with pytest.raises(PageStructureError, match="The page lists no offers"):
        parse_offers_page(BeautifulSoup("<html><body></body></html>", HTML_PARSER), URL, de)


def test_offers_captcha(de: ProductsLocale) -> None:
    with pytest.raises(CaptchaError):
        parse_offers_page(BeautifulSoup(CAPTCHA_PAGE, HTML_PARSER), URL, de)
