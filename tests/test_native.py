"""The pages of amazon.de in German (``--language native``)."""

import datetime
from decimal import Decimal
from pathlib import Path

import pytest
import responses
from amazonauth.constants import AuthConstants

from amazon_products.client import ProductsClient
from amazon_products.constants import NativeLanguageConstants
from amazon_products.exceptions import ProductsError
from amazon_products.locales import NativeLanguage, get_locale, native_language_of
from amazon_products.locales.base import ProductsLocale
from amazon_products.locales.de import GermanProductsLocale
from amazon_products.locales.en import EnglishProductsLocale
from amazon_products.models import BestSellersRank, Condition, Language, Money, SellerRating
from amazon_products.parse.offers import parse_offers_page
from amazon_products.parse.product import parse_product_page
from amazon_products.parse.reviews import parse_reviews_page, parse_reviews_stream
from amazon_products.parse.search import parse_search_page
from amazon_products.parse.seller import parse_seller_page
from tests.conftest import (
    DE_BASE_URL,
    DE_NATIVE_OFFERS,
    DE_NATIVE_PRODUCT,
    DE_NATIVE_REVIEWS,
    DE_NATIVE_REVIEWS_PAGE_2,
    DE_NATIVE_SEARCH,
    DE_NATIVE_SEARCH_FILTERED,
    DE_NATIVE_SELLER,
    DE_PRODUCT_ASIN,
    DE_REVIEWS_URL,
    DE_SELLER_ID,
    html_response,
    make_session,
    read_fixture,
    soup_of,
)

SEARCH_URL = f"{DE_BASE_URL}/s?k=usb+c+kabel"
PRODUCT_URL = f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}"


def eur(amount: str) -> Money:
    return Money(Decimal(amount), "EUR")


@pytest.mark.parametrize(
    ("site", "locale", "cookie", "accept_language"),
    [
        ("amazon.de", "de_DE", "lc-acbde", "de-DE,de;q=0.9"),
        ("https://www.amazon.com/", "en_US", "lc-main", "en-US,en;q=0.9"),
        ("amazon.co.uk", "en_GB", "lc-acbuk", "en-GB,en;q=0.9"),
    ],
)
def test_native_language_of(site: str, locale: str, cookie: str, accept_language: str) -> None:
    language = native_language_of(site)
    assert language == NativeLanguage(locale, cookie)
    assert language.code == locale.split("_")[0]
    assert language.accept_language == accept_language


@pytest.mark.parametrize(
    ("site", "message"),
    [
        ("amazon.fr", "The own language of amazon.fr is not supported, only English is."),
        ("amazon.xyz", "amazon.xyz is not a known Amazon site."),
    ],
)
def test_native_language_unsupported(site: str, message: str) -> None:
    with pytest.raises(ProductsError, match=message.replace(".", r"\.")):
        native_language_of(site)
    with pytest.raises(ProductsError, match=message.replace(".", r"\.")):
        get_locale(site, Language.NATIVE)


def test_get_locale_native() -> None:
    de = get_locale("amazon.de", Language.NATIVE)
    assert isinstance(de, GermanProductsLocale)
    assert de.currency == "EUR"
    com = get_locale("amazon.com", Language.NATIVE)
    assert isinstance(com, EnglishProductsLocale)
    assert com.currency == "USD"
    assert isinstance(get_locale("amazon.de", Language.ENGLISH), EnglishProductsLocale)


def test_constants_native(tmp_path: Path) -> None:
    session = make_session(tmp_path, native=True)
    constants = session.config.constants
    assert isinstance(constants, NativeLanguageConstants)
    assert constants.REQUEST_COOKIES == {"lc-acbde": "de_DE"}
    assert constants.BASE_HEADERS["Accept-Language"] == "de-DE,de;q=0.9"
    # The class keeps its own values, so other sessions are not changed.
    assert NativeLanguageConstants.REQUEST_COOKIES == {}
    assert AuthConstants.BASE_HEADERS.get("Accept-Language") != "de-DE,de;q=0.9"
    constants.apply_domain("amazon.co.uk")
    assert constants.REQUEST_COOKIES == {"lc-acbuk": "en_GB"}
    assert constants.BASE_HEADERS["Accept-Language"] == "en-GB,en;q=0.9"


def test_constants_english(tmp_path: Path) -> None:
    constants = make_session(tmp_path).config.constants
    assert not isinstance(constants, NativeLanguageConstants)
    assert constants.REQUEST_COOKIES == {"lc-acbde": "en_GB"}


def test_client_language(tmp_path: Path) -> None:
    native = ProductsClient(make_session(tmp_path, native=True), delay=0)
    assert native.language == Language.NATIVE
    assert isinstance(native.locale, GermanProductsLocale)
    english = ProductsClient(make_session(tmp_path), delay=0)
    assert english.language == Language.ENGLISH
    assert isinstance(english.locale, EnglishProductsLocale)


def test_client_native_unsupported_site(tmp_path: Path) -> None:
    with pytest.raises(ProductsError, match=r"The own language of amazon\.fr is not supported"):
        make_session(tmp_path, domain="amazon.fr", native=True)


def test_client_reviews_native(tmp_path: Path, mock: responses.RequestsMock) -> None:
    html_response(mock, DE_REVIEWS_URL, DE_NATIVE_REVIEWS)
    client = ProductsClient(make_session(tmp_path, native=True), delay=0, retry_delay=0)
    reviews = client.reviews(DE_PRODUCT_ASIN)
    assert (reviews.rating, reviews.rating_count, reviews.review_count) == (Decimal("4.8"), 8887, 3036)
    assert mock.calls[0].request.headers["Accept-Language"] == "de-DE,de;q=0.9"
    assert "lc-acbde=de_DE" in mock.calls[0].request.headers["Cookie"]


def test_search_page(de_native: ProductsLocale) -> None:
    page = parse_search_page(soup_of(DE_NATIVE_SEARCH), SEARCH_URL, 1, DE_BASE_URL, de_native)
    assert (page.total_results, page.total_results_more, page.has_next_page) == (20000, True, True)
    assert len(page.items) == 22
    first = page.items[0]
    assert first.asin == "B0GX5WF5B9"
    assert first.title.startswith("LISEN 240W USB C Kabel")
    assert (first.prime, first.badges) == (True, ["Befristetes Angebot"])
    assert [(item.price, item.list_price, item.list_price_label) for item in page.items[:3]] == [
        (eur("10.98"), eur("12.99"), "UVP"),
        (eur("6.28"), eur("7.99"), "Statt"),
        (eur("8.99"), None, None),
    ]
    assert [(item.rating, item.rating_count) for item in page.items[:2]] == [
        (Decimal("4.6"), 15690),
        (Decimal("4.5"), 22491),
    ]
    assert first.bought_past_month == "3000+ Mal im letzten Monat gekauft"


def test_search_page_filtered(de_native: ProductsLocale) -> None:
    page = parse_search_page(soup_of(DE_NATIVE_SEARCH_FILTERED), SEARCH_URL, 1, DE_BASE_URL, de_native)
    assert (page.total_results, page.total_results_more, len(page.items)) == (124, False, 22)
    active = {group.key: [option.value for option in group.options if option.active] for group in page.filters}
    assert (active["p_85"], active["p_72"], active["p_123"]) == (
        ["p_85:20943776031"],
        ["p_72:419117031"],
        ["p_123:3271"],
    )


def test_product_page(de_native: ProductsLocale) -> None:
    product = parse_product_page(soup_of(DE_NATIVE_PRODUCT), PRODUCT_URL, DE_PRODUCT_ASIN, DE_BASE_URL, de_native)
    assert product.title == "Anker 240W USB C auf USB C kabel PD 3.1 [2 Stück 1,8m]"
    assert product.brand == "Anker"
    assert [crumb.name for crumb in product.breadcrumbs][-1] == "USB-Kabel"
    assert (product.price, product.unit_price, product.unit) == (eur("12.99"), eur("3.61"), "Meter")
    assert product.availability == "Auf Lager"
    assert product.delivery is not None and product.delivery.startswith("GRATIS Lieferung Heute")
    assert (product.sold_by, product.seller_id, product.ships_from) == ("AnkerDirect DE", DE_SELLER_ID, "Amazon")
    assert product.other_offers == "Neu (4) ab 12,99€ Heute bis 22 Uhr"
    assert product.promotions == ["Spare 5 % bei 4 ausgewählten Artikeln"]
    assert product.badges == ["Amazons Tipp"]
    assert (product.rating, product.rating_count) == (Decimal("4.8"), 8887)
    assert product.rating_histogram == {5: 90, 4: 7, 3: 2, 2: 0, 1: 1}
    assert product.best_sellers_rank == [
        BestSellersRank(7, "Computer & Zubehör"),
        BestSellersRank(2, "USB-Kabel"),
    ]
    assert "Amazon Bestseller-Rang" not in product.details
    assert product.details["Artikelgewicht"] == "50 g"
    assert len(product.features) == 5
    assert len(product.reviews) == 13
    review = product.reviews[1]
    assert (review.rating, review.date, review.country, review.helpful_count) == (
        5,
        datetime.date(2026, 10, 4),
        "Deutschland",
        3,
    )


def test_offers_page(de_native: ProductsLocale) -> None:
    page = parse_offers_page(soup_of(DE_NATIVE_OFFERS), f"{DE_BASE_URL}/gp/product/ajax/aodAjaxMain", de_native)
    assert page.total_offers == 3
    assert [offer.featured for offer in page.offers] == [True, False, False, False]
    featured = page.offers[0]
    assert (featured.price, featured.shipping, featured.unit_price) == (eur("12.99"), eur("0"), eur("3.61"))
    assert (featured.condition, featured.seller_name, featured.seller_id) == ("Neu", "AnkerDirect DE", DE_SELLER_ID)
    assert (featured.seller_rating, featured.seller_rating_count) == (Decimal(5), 206121)
    assert (featured.seller_positive_percent, featured.seller_positive_period) == (99, "letzten 12 Monaten")
    assert (page.offers[2].seller_rating, page.offers[2].seller_rating_count) == (Decimal("4.5"), 201)
    assert all(offer.prime and offer.ships_from == "Amazon" for offer in page.offers)


def test_seller_page(de_native: ProductsLocale) -> None:
    url = f"{DE_BASE_URL}/sp?seller={DE_SELLER_ID}"
    seller = parse_seller_page(soup_of(DE_NATIVE_SELLER), url, DE_SELLER_ID, de_native)
    assert (seller.name, seller.rating, seller.rating_count, seller.positive_percent) == (
        "AnkerDirect DE",
        Decimal("4.9"),
        10221,
        99,
    )
    assert seller.ratings == [
        SellerRating("30 days", Decimal("4.9"), 1052),
        SellerRating("90 days", Decimal("4.9"), 2633),
        SellerRating("12 months", Decimal("4.9"), 10221),
        SellerRating("lifetime", Decimal("4.9"), 206121),
    ]
    assert seller.business_details["Geschäftsname"] == "Anker Technology (UK) Ltd"
    assert [(feedback.rating, feedback.author, feedback.date) for feedback in seller.feedback] == [
        (rating, f"Customer {number}", datetime.date(2026, 12, 7))
        for number, rating in enumerate([3, 5, 5, 3, 5], start=1)
    ]


def test_reviews_page(de_native: ProductsLocale) -> None:
    url = f"{DE_BASE_URL}/product-reviews/{DE_PRODUCT_ASIN}"
    page = parse_reviews_page(soup_of(DE_NATIVE_REVIEWS), url, de_native)
    assert (page.rating, page.rating_count, page.review_count) == (Decimal("4.8"), 8887, 3036)
    assert page.rating_histogram == {5: 90, 4: 7, 3: 2, 2: 0, 1: 1}
    assert page.paging is not None
    assert len(page.reviews) == 10
    first = page.reviews[0]
    assert (first.title, first.author, first.verified_purchase) == ("Robustes Kabel, lädt schnell", "Reviewer 1", True)
    assert (first.rating, first.date, first.country, first.helpful_count) == (
        5,
        datetime.date(2026, 11, 17),
        "Deutschland",
        5,
    )
    stream = parse_reviews_stream(read_fixture(DE_NATIVE_REVIEWS_PAGE_2), url, de_native)
    assert len(stream.reviews) == 10
    assert stream.paging is not None
    assert (stream.reviews[0].date, stream.reviews[0].country) == (datetime.date(2026, 11, 4), "Deutschland")


@pytest.mark.parametrize(
    ("text", "money"),
    [
        ("12,99 €", eur("12.99")),
        ("1.234,56€", eur("1234.56")),
        ("€5", eur("5")),
        ("-2,00 €", eur("-2.00")),
        ("1,2,3", None),
    ],
)
def test_parse_money(de_native: ProductsLocale, text: str, money: Money | None) -> None:
    assert de_native.parse_money(text) == money


def test_numbers_and_texts(de_native: ProductsLocale) -> None:
    assert de_native.parse_int("15.690") == 15690
    assert de_native.parse_rating("4,6 von 5 Sternen") == Decimal("4.6")
    assert de_native.parse_rating("4,6 von 5") == Decimal("4.6")
    assert de_native.parse_rating_count("15.690 Bewertungen") == 15690
    assert de_native.parse_rating_count("8.887 globale Bewertungen") == 8887
    assert de_native.parse_rating_count("1 Bewertung") == 1
    assert de_native.parse_total_results("1-16 von mehr als 20.000 Ergebnissen oder Vorschlägen für") == (20000, True)
    assert de_native.parse_total_results("1-22 von 124 Ergebnissen für") == (124, False)
    assert de_native.parse_total_results("1 Ergebnis für") == (1, False)
    assert de_native.is_bought_past_month("3000+ Mal im letzten Monat gekauft")
    assert not de_native.is_bought_past_month("Amazons Tipp")
    assert de_native.is_condition("Neu", Condition.NEW)
    assert de_native.is_condition("Gebraucht - Wie neu", Condition.USED)
    assert de_native.is_condition("Generalüberholt", Condition.RENEWED)
    assert de_native.list_price_label("UVP:") == "UVP"


def test_product_texts(de_native: ProductsLocale) -> None:
    assert de_native.parse_histogram_row("90 Prozent der Bewertungen haben 5 Sterne") == (5, 90)
    assert de_native.parse_histogram_row("1 % der Bewertungen haben 1 Stern") == (1, 1)
    assert de_native.brand_of_byline("Besuche den Anker-Store") == "Anker"
    assert de_native.brand_of_byline("Marke: Amazon Basics") == "Amazon Basics"
    assert de_native.parse_best_sellers_rank("Nr. 1.234 in Elektronik & Foto (Siehe Top 100)") == BestSellersRank(
        1234, "Elektronik & Foto"
    )
    assert de_native.is_ships_from_and_sold_by("Versand und Verkauf durch")
    assert de_native.is_ships_from_and_sold_by("Versender / Verkäufer")
    assert not de_native.is_ships_from_and_sold_by("Verkauf durch")


@pytest.mark.parametrize(
    ("text", "date"),
    [
        ("3. Dezember 2026", datetime.date(2026, 12, 3)),
        ("12. März 2019", datetime.date(2019, 3, 12)),
        ("1. Okt. 2020", datetime.date(2020, 10, 1)),
        ("7.Mai 2021", datetime.date(2021, 5, 7)),
        ("3. Foo 2026", None),
        ("December 3, 2026", None),
    ],
)
def test_parse_date(de_native: ProductsLocale, text: str, date: datetime.date | None) -> None:
    assert de_native.parse_date(text) == date


def test_review_texts(de_native: ProductsLocale) -> None:
    assert de_native.parse_review_date("Bewertet in Deutschland am 3. Dezember 2026") == (
        "Deutschland",
        datetime.date(2026, 12, 3),
    )
    assert de_native.parse_review_date("Bewertet in der Türkei am 1. Juni 2025") == (
        "Türkei",
        datetime.date(2025, 6, 1),
    )
    assert de_native.parse_review_date("Bewertet in den Vereinigten Staaten am 2. Mai 2024") == (
        "Vereinigten Staaten",
        datetime.date(2024, 5, 2),
    )
    assert de_native.parse_helpful_count("Eine Person fand diese Informationen hilfreich") == 1
    assert de_native.parse_helpful_count("1.234 Personen fanden diese Informationen hilfreich") == 1234
    assert de_native.parse_helpful_count("6 Personen fanden dies hilfreich") == 6
    assert de_native.parse_helpful_count("Hilfreich") == 0


def test_seller_texts(de_native: ProductsLocale) -> None:
    assert de_native.parse_positive("99 % positiv in den letzten 12 Monaten (206121 Bewertungen)") == (
        99,
        "letzten 12 Monaten",
    )
    assert de_native.parse_positive("96% positive Bewertungen über die gesamte Laufzeit") == (
        96,
        "gesamte Laufzeit",
    )
    assert de_native.parse_positive("Gerade gestartet") is None
    assert de_native.is_free(" GRATIS ")
    assert de_native.is_free("Kostenlos")
    assert not de_native.is_free("3,99 €")
    assert de_native.parse_feedback_byline("Von Customer 1 am 7. Dezember 2026.") == (
        "Customer 1",
        datetime.date(2026, 12, 7),
    )
