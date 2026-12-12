import datetime
from decimal import Decimal

import pytest
from bs4 import BeautifulSoup

from amazon_products.exceptions import CaptchaError, PageStructureError
from amazon_products.locales.base import ProductsLocale
from amazon_products.models import BestSellersRank, Breadcrumb, Money, Product
from amazon_products.parse.product import parse_product_page
from tests.conftest import (
    CAPTCHA_PAGE,
    COM_BASE_URL,
    COM_PRODUCT,
    COM_PRODUCT_UNAVAILABLE,
    DE_BASE_URL,
    DE_PRODUCT,
    DE_PRODUCT_AMAZON,
    DE_PRODUCT_ASIN,
    DE_PRODUCT_COUPON,
    DE_PRODUCT_DEAL,
    HTML_PARSER,
    soup_of,
)

URL = f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}"
ASIN = "B000000001"
USB_CABLES = [
    Breadcrumb("Computer & Accessories", "340843031"),
    Breadcrumb("Accessories", "427958031"),
    Breadcrumb("Cables & Accessories", "22209181031"),
    Breadcrumb("Cables", "430057031"),
    Breadcrumb("USB Cables", "430093031"),
]


def eur(amount: str) -> Money:
    return Money(Decimal(amount), "EUR")


def parse(name: str, locale: ProductsLocale, base_url: str = DE_BASE_URL) -> Product:
    return parse_product_page(soup_of(name), URL, DE_PRODUCT_ASIN, base_url, locale)


def parse_html(body: str, locale: ProductsLocale) -> Product:
    html = f"<html><body><span id='productTitle'>A product</span>{body}</body></html>"
    return parse_product_page(BeautifulSoup(html, HTML_PARSER), URL, ASIN, DE_BASE_URL, locale)


def test_product_de(de: ProductsLocale) -> None:
    product = parse(DE_PRODUCT, de)
    assert product.asin == DE_PRODUCT_ASIN
    assert product.url == URL
    assert product.title == "Anker 240 W USB C to USB C Cable PD 3.1 [Pack of 2] 1.8 m"
    assert product.brand == "Anker"
    assert product.store_url == f"{DE_BASE_URL}/-/en/stores/Anker/page/76AFD8C1-B1E8-435E-B899-01CCBD55FB76"
    assert product.breadcrumbs == USB_CABLES
    assert product.price == eur("12.99")
    assert (product.list_price, product.list_price_label, product.savings_percent) == (None, None, None)
    assert (product.unit_price, product.unit) == (eur("6.50"), "count")
    assert (product.coupon, product.deal) == (None, None)
    assert product.promotions == ["Savings Buy 4, save 5%"]
    assert product.availability == "In stock"
    assert product.delivery is not None and product.delivery.startswith("FREE delivery Today")
    assert product.fastest_delivery is None
    assert (product.sold_by, product.seller_id, product.ships_from) == ("AnkerDirect DE", "A2PGPJL0BBLHLX", "Amazon")
    assert product.other_offers == "New (4) from €12.99 Today by 15hour"
    assert (product.rating, product.rating_count) == (Decimal("4.8"), 8867)
    assert product.rating_histogram == {5: 90, 4: 7, 3: 2, 2: 0, 1: 1}
    assert product.bought_past_month == "5K+ bought in past month"
    assert product.badges == ["Amazon's Choice"]
    assert len(product.features) == 5
    assert product.features[0].startswith("Full-speed charging at 240W")
    assert product.description is None
    assert product.details["Item Weight"] == "50 g"
    assert product.details["ASIN"] == DE_PRODUCT_ASIN
    assert "Best Sellers Rank" not in product.details
    assert "Customer Reviews" not in product.details
    assert product.best_sellers_rank == [
        BestSellersRank(7, "Computer & Accessories"),
        BestSellersRank(2, "USB Cables"),
    ]
    assert product.date_first_available is None


def test_product_de_variations(de: ProductsLocale) -> None:
    size, colour = parse(DE_PRODUCT, de).variations
    assert (size.key, size.name, size.selected, len(size.options)) == ("size_name", "Size Name", "1,8m+1,8m", 6)
    assert (colour.key, colour.name, colour.selected, len(colour.options)) == (
        "color_name",
        "Colour Name",
        "BlackS.",
        3,
    )
    assert [option.asin for option in size.options if option.selected] == [DE_PRODUCT_ASIN]
    assert [option.label for option in colour.options if option.selected] == ["BlackS."]
    assert all(option.label for option in size.options + colour.options)


def test_product_de_images(de: ProductsLocale) -> None:
    images = parse(DE_PRODUCT, de).images
    assert len(images) == 8
    assert images[0] == "https://m.media-amazon.com/images/I/71uvfb9TpWL.jpg"
    assert len(set(images)) == len(images)


def test_product_de_reviews(de: ProductsLocale) -> None:
    reviews = parse(DE_PRODUCT, de).reviews
    assert len(reviews) == 13
    assert len({review.id for review in reviews}) == 13
    first = reviews[0]
    assert first.id == "R2AMIYT9U2MF5C"
    assert first.rating == 5
    assert first.title == 'High Power charging and fast data transfer rates for "smart" devices.'
    assert first.author == "Reviewer 1"
    assert (first.country, first.date) == ("Germany", datetime.date(2026, 12, 3))
    assert first.variant == "Size Name: 1,8m+1,8m Colour Name: BlackS."
    assert first.verified_purchase is True
    assert first.text is not None and first.text.startswith("The EU may have thought")
    assert first.helpful_count == 0
    assert [review.helpful_count for review in reviews[1:3]] == [1, 6]


def test_product_de_sold_by_amazon(de: ProductsLocale) -> None:
    product = parse(DE_PRODUCT_AMAZON, de)
    assert product.brand == "Amazon Basics"
    assert product.price == eur("4.93")
    assert (product.unit_price, product.unit) == (None, None)
    assert product.promotions == ["10% off on any 4 qualifying items"]
    assert (product.sold_by, product.seller_id, product.ships_from) == ("Amazon", None, "Amazon")
    assert product.other_offers is None
    assert (product.rating, product.rating_count) == (Decimal("4.6"), 57391)
    assert product.badges == []


def test_product_de_coupon(de: ProductsLocale) -> None:
    product = parse(DE_PRODUCT_COUPON, de)
    assert product.brand == "RAVIAD"
    assert product.price == eur("7.99")
    assert product.coupon == "Apply 20% voucher"
    assert product.promotions == ["Savings Buy 4, save 5%"]
    assert (product.sold_by, product.seller_id) == ("LGX DIRECT", "A1PU3SKK7C9W3M")


def test_product_de_deal(de: ProductsLocale) -> None:
    product = parse(DE_PRODUCT_DEAL, de)
    assert product.price == eur("10.98")
    assert (product.list_price, product.list_price_label, product.savings_percent) == (eur("12.99"), "RRP", 15)
    assert (product.unit_price, product.unit) == (eur("2.75"), "count")
    assert product.deal == "Limited time deal"
    assert (product.sold_by, product.seller_id) == ("B King", "A1CBOI11SQM4LR")
    assert [variation.key for variation in product.variations] == ["color_name", "size_name", "number_of_items"]


def test_product_com(com: ProductsLocale) -> None:
    product = parse(COM_PRODUCT, com, COM_BASE_URL)
    assert product.url == f"{COM_BASE_URL}/dp/{DE_PRODUCT_ASIN}"
    assert product.title == "Anker USB A to USB C Cable, USB to USB C Cable (2 Pack, 6ft, Black)"
    assert product.brand == "Anker"
    assert product.store_url == f"{COM_BASE_URL}/stores/Anker/page/D24FDA17-DECF-46BB-AF47-AF4647D2B1F8"
    assert [crumb.name for crumb in product.breadcrumbs][-1] == "USB Cables"
    assert product.price == eur("9.26")
    assert (product.unit_price, product.unit) == (eur("4.63"), "count")
    assert product.promotions == []
    assert product.availability == "In Stock"
    assert product.delivery == "Delivery Thursday, December 17"
    assert product.fastest_delivery == "Or fastest delivery Monday, December 14"
    assert (product.sold_by, product.seller_id, product.ships_from) == ("AnkerDirect", "A294P4X9EWVXLJ", "Amazon")
    assert (product.rating, product.rating_count) == (Decimal("4.7"), 150742)
    assert product.rating_histogram == {5: 84, 4: 10, 3: 3, 2: 1, 1: 2}
    # The product overview and the technical details both list the brand; the first one counts
    assert product.details["Brand"] == "Anker"
    assert product.details["Color"] == "Black"
    assert product.best_sellers_rank == [BestSellersRank(2, "USB Cables")]
    assert [(variation.key, variation.name) for variation in product.variations] == [
        ("color_name", "Color"),
        ("size_name", "Size"),
        ("total_product_quantity", "Total product quantity"),
    ]
    assert product.reviews == []


def test_product_com_unavailable(com: ProductsLocale) -> None:
    product = parse(COM_PRODUCT_UNAVAILABLE, com, COM_BASE_URL)
    assert product.price is None
    assert product.availability is not None
    assert product.availability.startswith("This item cannot be shipped to your selected delivery location.")
    assert (product.delivery, product.sold_by, product.seller_id, product.ships_from) == (None, None, None, None)
    assert (product.rating, product.rating_count) == (Decimal("4.7"), 92690)
    assert product.bought_past_month is None
    assert product.best_sellers_rank == [BestSellersRank(1, "USB Cables")]


def test_no_title(de: ProductsLocale) -> None:
    with pytest.raises(PageStructureError, match="no product title"):
        parse_product_page(BeautifulSoup("<html><body></body></html>", HTML_PARSER), URL, ASIN, DE_BASE_URL, de)


def test_captcha(de: ProductsLocale) -> None:
    with pytest.raises(CaptchaError):
        parse_product_page(BeautifulSoup(CAPTCHA_PAGE, HTML_PARSER), URL, ASIN, DE_BASE_URL, de)


def test_minimal_page(de: ProductsLocale) -> None:
    assert parse_html("", de) == Product(asin=ASIN, url=f"{DE_BASE_URL}/dp/{ASIN}", title="A product")


def test_fallback_price(de: ProductsLocale) -> None:
    product = parse_html(
        "<div id='corePrice_feature_div'><span class='a-price'><span class='a-offscreen'>€19.99</span></span></div>",
        de,
    )
    assert product.price == eur("19.99")


def test_unit_price_without_unit(de: ProductsLocale) -> None:
    product = parse_html(
        "<div id='corePriceDisplay_desktop_feature_div'><span class='pricePerUnit'>"
        "<span class='a-price'><span class='a-offscreen'>€1.00</span></span></span></div>",
        de,
    )
    assert (product.unit_price, product.unit) == (eur("1.00"), None)


def test_ships_from_and_sold_by(de: ProductsLocale) -> None:
    product = parse_html(
        "<div id='merchantInfoFeature_feature_div'>"
        "<span class='offer-display-feature-label'>Ships from and sold by</span>"
        "<span class='offer-display-feature-text-message'>Some Shop</span></div>",
        de,
    )
    assert (product.sold_by, product.ships_from) == ("Some Shop", "Some Shop")


def test_seller_only(de: ProductsLocale) -> None:
    product = parse_html(
        "<div id='merchantInfoFeature_feature_div'>"
        "<span class='offer-display-feature-label'>Sold by</span>"
        "<span class='offer-display-feature-text-message'>Some Shop</span></div>"
        "<a id='sellerProfileTriggerId' href='/gp/help/seller/at-a-glance.html'>Some Shop</a>",
        de,
    )
    assert (product.sold_by, product.seller_id, product.ships_from) == ("Some Shop", None, None)


def test_rating_count_text(de: ProductsLocale) -> None:
    product = parse_html("<span id='acrCustomerReviewText'>1,234 ratings</span>", de)
    assert product.rating_count == 1234


def test_histogram_without_ratings(de: ProductsLocale) -> None:
    product = parse_html(
        "<ul id='histogramTable'>"
        "<li><span class='a-offscreen'>0 percent of reviews have 5 stars</span></li>"
        "<li><span class='a-offscreen'>no ratings</span></li>"
        "<li><span class='a-offscreen'>10 percent of reviews have 5 stars</span></li></ul>",
        de,
    )
    assert product.rating_histogram == {5: 0}


def test_detail_bullets(de: ProductsLocale) -> None:
    product = parse_html(
        "<div id='detailBullets_feature_div'><ul>"
        "<li><span class='a-list-item'><span class='a-text-bold'>Date First Available \u200f : \u200e</span>"
        "<span>12 Mar. 2019</span></span></li>"
        "<li><span class='a-list-item'><span class='a-text-bold'>Manufacturer :</span><span>Anker</span></span></li>"
        "<li><span class='a-list-item'><span class='a-text-bold'>Brand :</span><span>Anker</span></span></li>"
        "<li><span class='a-list-item'><span class='a-text-bold'>Empty :</span><span> </span></span></li>"
        "<li><span class='a-list-item'><span class='a-text-bold'>No value :</span></span></li>"
        "<li><span class='a-list-item'>No name</span></li>"
        "</ul></div>",
        de,
    )
    assert product.details == {"Date First Available": "12 Mar. 2019", "Manufacturer": "Anker", "Brand": "Anker"}
    assert product.date_first_available == datetime.date(2019, 3, 12)
    assert product.brand == "Anker"


def test_detail_table(de: ProductsLocale) -> None:
    product = parse_html(
        "<table id='prodDetails'>"
        "<tr><th>Best Sellers Rank</th><td>#1,234 in Electronics (See Top 100)</td></tr>"
        "<tr><th>Customer Reviews</th><td>4.8 out of 5 stars</td></tr>"
        "<tr><th>Brand</th><td>First</td></tr>"
        "<tr><th>Brand</th><td>Second</td></tr>"
        "<tr><th> </th><td>No name</td></tr>"
        "<tr><td>Only one cell</td></tr>"
        "</table>"
        "<a id='bylineInfo'>Brand: Other</a>",
        de,
    )
    assert product.details == {"Brand": "First"}
    assert product.best_sellers_rank == [BestSellersRank(1234, "Electronics")]
    # The brand of the details wins over the byline
    assert (product.brand, product.store_url) == ("First", None)


def test_byline(de: ProductsLocale) -> None:
    product = parse_html(
        "<a id='visitStoreDesktopUrl' href='https://www.amazon.de/stores/Anker/page/1?ref_=ast_bln'>"
        "Visit the Anker Store</a>",
        de,
    )
    assert (product.brand, product.store_url) == ("Anker", f"{DE_BASE_URL}/stores/Anker/page/1")


def test_breadcrumbs(de: ProductsLocale) -> None:
    product = parse_html(
        "<div id='wayfinding-breadcrumbs_feature_div'><ul>"
        "<li><a href='/b/?node=1'>Electronics</a></li><li><a href='/b/'> </a></li><li><a>Cables</a></li></ul></div>",
        de,
    )
    assert product.breadcrumbs == [Breadcrumb("Electronics", "1"), Breadcrumb("Cables")]


def test_variations(de: ProductsLocale) -> None:
    product = parse_html(
        "<div id='inline-twister-row-color_name'><ul>"
        "<li data-asin='B000000001' data-initiallyselected='true'><img alt='Black'></li>"
        "<li data-asin='B000000001'><img alt='Black again'></li>"
        "<li data-asin='B000000002' data-initiallyunavailable='true'><span>White</span></li>"
        "<li data-asin='B000000003'></li>"
        "<li data-asin='invalid'>Invalid</li>"
        "<li data-asin=''>Empty</li>"
        "</ul></div>",
        de,
    )
    (variation,) = product.variations
    assert (variation.key, variation.name, variation.selected) == ("color_name", "color_name", None)
    assert [(o.asin, o.label, o.selected, o.available) for o in variation.options] == [
        ("B000000001", "Black", True, True),
        ("B000000002", "White", False, False),
        ("B000000003", "B000000003", False, True),
    ]


def test_images(de: ProductsLocale) -> None:
    product = parse_html(
        "<img id='landingImage' src='https://m.media-amazon.com/images/I/AAA._AC_SX300_.jpg'>"
        "<div id='altImages'><img src='https://m.media-amazon.com/images/I/AAA._AC_US40_.jpg'>"
        "<img src='https://m.media-amazon.com/images/G/01/play-icon.svg'><img></div>",
        de,
    )
    assert product.images == ["https://m.media-amazon.com/images/I/AAA.jpg"]


def test_reviews(de: ProductsLocale) -> None:
    product = parse_html(
        "<div data-hook='review' id='R1'><span data-hook='review-title'>Good</span>"
        "<span data-hook='review-date'>Something else</span></div>"
        "<div data-hook='review' id='R1'><span data-hook='review-title'>Again</span></div>"
        "<div data-hook='review' id=''><span data-hook='review-title'>No ID</span></div>",
        de,
    )
    (review,) = product.reviews
    assert (review.id, review.title, review.rating, review.date, review.country) == ("R1", "Good", None, None, None)
    assert (review.verified_purchase, review.helpful_count) == (False, 0)


def test_coupon_and_promotions(de: ProductsLocale) -> None:
    product = parse_html(
        "<div id='promoPriceBlockMessage_feature_div'>"
        "<div><span><label id='greenBadge1'>Savings</label>"
        "<span id='promoMessage1'>Buy 4, save 5% <a href='#'>Terms</a></span></span></div>"
        "<div><span><label id='greenBadge2'>Savings</label>"
        "<span id='promoMessage2'>Buy 4, save 5% <a href='#'>Terms</a></span></span></div>"
        "<span class='couponLabelText'>Apply 20% voucher <!-- note --> | <a href='#'>Terms</a></span></div>",
        de,
    )
    assert product.coupon == "Apply 20% voucher"
    assert product.promotions == ["Savings Buy 4, save 5%"]
