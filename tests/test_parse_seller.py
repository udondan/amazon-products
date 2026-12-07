import datetime
from decimal import Decimal

import pytest
from bs4 import BeautifulSoup

from amazon_products.exceptions import PageStructureError
from amazon_products.locales.base import ProductsLocale
from amazon_products.models import Seller, SellerFeedback, SellerRating
from amazon_products.parse.seller import parse_seller_page
from tests.conftest import COM_SELLER, COM_SELLER_ID, DE_SELLER, DE_SELLER_ID, HTML_PARSER, soup_of

URL = f"https://www.amazon.de/sp?seller={DE_SELLER_ID}"
DATE = datetime.date(2026, 12, 7)


def parse_html(body: str, locale: ProductsLocale) -> Seller:
    html = f"<html><body><h1 id='seller-name'>A seller</h1>{body}</body></html>"
    return parse_seller_page(BeautifulSoup(html, HTML_PARSER), URL, DE_SELLER_ID, locale)


def test_seller_de(de: ProductsLocale) -> None:
    seller = parse_seller_page(soup_of(DE_SELLER), URL, DE_SELLER_ID, de)
    assert (seller.id, seller.url, seller.name) == (DE_SELLER_ID, URL, "AnkerDirect DE")
    assert (seller.rating, seller.positive_percent, seller.rating_count) == (Decimal("4.9"), 99, 10217)
    assert seller.ratings == [
        SellerRating("30 days", Decimal("4.9"), 1048),
        SellerRating("90 days", Decimal("4.9"), 2629),
        SellerRating("12 months", Decimal("4.9"), 10217),
        SellerRating("lifetime", Decimal("4.9"), 206117),
    ]
    assert seller.rating_histogram == {5: 94, 4: 5, 3: 0, 2: 0, 1: 0}
    assert seller.customer_service_phone == "+00 000000000"
    assert seller.business_details == {
        "Business Name": "Anker Technology (UK) Ltd",
        "Business Type": "Privately-owned business",
        "Trade Register Number": "8766135",
        "VAT Number": "DE295307777",
        "Phone number": "+00 000000000",
        "Email": "seller@example.com",
    }
    assert seller.business_address == ["39", "Clarendon Road", "WATFORD", "Hertfordshire", "WD17 1JA", "GB"]
    assert len(seller.feedback) == 5
    assert seller.feedback[0] == SellerFeedback(
        rating=5, text="Alles bestens, vielen Dank!", author="Customer 1", date=DATE
    )


def test_seller_com(com: ProductsLocale) -> None:
    seller = parse_seller_page(soup_of(COM_SELLER), URL, COM_SELLER_ID, com)
    assert (seller.name, seller.rating, seller.rating_count) == ("AnkerDirect", Decimal("4.9"), 24825)
    assert seller.ratings[0] == SellerRating("30 days", Decimal("4.8"), 1526)
    assert seller.customer_service_phone == "+00 000000000"
    assert seller.business_details == {"Business Name": "FANTASIA TRADING LLC"}
    assert seller.business_address == ["5350 ONTARIO MILLS PKWY STE 100", "ONTARIO", "CA", "91764-5137", "US"]
    struck_out = seller.feedback[2]
    assert (struck_out.rating, struck_out.author, struck_out.date) == (2, "Customer 3", DATE)
    assert struck_out.text == (
        "I don\u2019t want either of the rugs I purchased. But every time I try to return, it only lets me return 1. "
        "If I try to return the second rug it says I\u2019ve already requested to return that item."
    )
    assert struck_out.amazon_message == (
        "This item was fulfilled by Amazon, and we take responsibility for this fulfillment experience."
    )


def test_seller_keeps_page(de: ProductsLocale) -> None:
    """Parsing leaves the page as it is, so it can be parsed again with the same result."""
    soup = soup_of(DE_SELLER)
    html = str(soup)
    first = parse_seller_page(soup, URL, DE_SELLER_ID, de)
    assert str(soup) == html
    assert parse_seller_page(soup, URL, DE_SELLER_ID, de) == first


def test_seller_minimal(com: ProductsLocale) -> None:
    seller = parse_html("", com)
    assert seller == Seller(id=DE_SELLER_ID, url=URL, name="A seller")


def test_seller_details_and_response(com: ProductsLocale) -> None:
    body = """
    <div id="seller-feedback-summary-histogram"><table>
      <tr id="star5"><td><div role="progressbar" aria-valuenow="90"></div></td></tr>
      <tr id="starX"><td><div role="progressbar" aria-valuenow="5"></div></td></tr>
      <tr id="star1"><td></td></tr>
    </table></div>
    <div id="page-section-detail-seller-info">
      <div class="a-row"><span class="a-text-bold">Business Name:</span><span>Example Ltd</span></div>
      <div class="a-row"><span class="a-text-bold">Empty:</span></div>
      <div class="a-row"><span>No name</span></div>
      <div class="a-row"><span class="a-text-bold"> </span><span>No name either</span></div>
      <div class="a-row indent-left"><span>1 Example Street</span></div>
      <div class="a-row indent-left"></div>
    </div>
    <div id="feedback-table"><div class="feedback-row">
      <div class="feedback-main">
        <span class="feedback-text">Slow.</span>
        <span class="feedback-rater">Someone wrote this</span>
      </div>
      <div class="feedback-response"><span class="feedback-text">
        <span>Sorry…</span><span class="expandable-expanded-text">Sorry for the delay.</span>
      </span></div>
    </div></div>
    """
    seller = parse_html(body, com)
    assert seller.rating_histogram == {5: 90}
    assert seller.business_details == {"Business Name": "Example Ltd"}
    assert seller.business_address == ["1 Example Street"]
    assert seller.feedback == [SellerFeedback(text="Slow.", response="Sorry for the delay.")]


def test_seller_no_page(de: ProductsLocale) -> None:
    with pytest.raises(PageStructureError, match="The page has no seller name"):
        parse_seller_page(BeautifulSoup("<html><body></body></html>", HTML_PARSER), URL, DE_SELLER_ID, de)
