import datetime
from decimal import Decimal

import pytest

from amazon_products.exceptions import ProductsError
from amazon_products.locales import get_locale, tld_of
from amazon_products.locales.base import ProductsLocale, normalize_space
from amazon_products.models import BestSellersRank, Condition, Money


@pytest.mark.parametrize(
    ("site", "tld", "currency"),
    [
        ("amazon.de", "de", "EUR"),
        ("https://www.amazon.co.uk", "co.uk", "GBP"),
        ("www.amazon.com", "com", "USD"),
        ("https://www.AMAZON.com.au/", "com.au", "AUD"),
    ],
)
def test_get_locale(site: str, tld: str, currency: str) -> None:
    assert tld_of(site) == tld
    assert get_locale(site).currency == currency


@pytest.mark.parametrize(
    ("site", "message"),
    [
        ("example.com", "'example.com' is not an Amazon site."),
        ("https://", "'https://' is not an Amazon site."),
        ("amazon.xyz", "amazon.xyz is not a known Amazon site."),
        ("amazon.com.br", "amazon.com.br does not offer its pages in English"),
    ],
)
def test_get_locale_unknown(site: str, message: str) -> None:
    with pytest.raises(ProductsError, match=message.replace(".", r"\.")):
        get_locale(site)


def test_normalize_space() -> None:
    assert normalize_space(" a\xa0 b\n c ") == "a b c"


@pytest.mark.parametrize(
    ("text", "money"),
    [
        ("€1,234.56", Money(Decimal("1234.56"), "EUR")),
        ("EUR 12.97", Money(Decimal("12.97"), "EUR")),
        ("£5", Money(Decimal("5.0"), "GBP")),
        ("$ 3.50", Money(Decimal("3.50"), "EUR")),
        ("12.5", Money(Decimal("12.5"), "EUR")),
        ("-€2.00", Money(Decimal("-2.00"), "EUR")),
        ("", None),
        (None, None),
        ("€", None),
        ("€1.2.3", None),
    ],
)
def test_parse_money(de: ProductsLocale, text: str | None, money: Money | None) -> None:
    assert de.parse_money(text) == money


def test_parse_numbers(de: ProductsLocale) -> None:
    assert de.parse_int("15,658") == 15658
    assert de.parse_int("") is None
    assert de.parse_int("12a") is None
    assert de.parse_amount(None) is None
    assert de.parse_rating("4.6 out of 5 stars") == Decimal("4.6")
    assert de.parse_rating("5 out of 5 stars") == Decimal("5")
    assert de.parse_rating("no rating") is None
    assert de.parse_rating(None) is None
    assert de.parse_rating_count("15,658 ratings") == 15658
    assert de.parse_rating_count("1 rating") == 1
    assert de.parse_rating_count("See all reviews") is None
    assert de.parse_rating_count(None) is None


@pytest.mark.parametrize(
    ("text", "total"),
    [
        ("1-24 of 82 results for", (82, False)),
        ("1-16 of over 40,000 results for", (40000, True)),
        ("1 result for", (1, False)),
        ("Results", None),
        (None, None),
    ],
)
def test_parse_total_results(de: ProductsLocale, text: str | None, total: tuple[int, bool] | None) -> None:
    assert de.parse_total_results(text) == total


def test_texts(de: ProductsLocale) -> None:
    assert de.list_price_label("RRP:") == "RRP"
    assert de.list_price_label(" Was: ") == "Was"
    assert de.list_price_label(":") is None
    assert de.list_price_label(None) is None
    assert de.is_bought_past_month("3K+ bought in past month")
    assert not de.is_bought_past_month("Amazon's Choice")
    assert de.is_condition("New", Condition.NEW)
    assert de.is_condition("Renewed", Condition.RENEWED)
    assert de.is_condition("Refurbished", Condition.RENEWED)
    assert not de.is_condition("Used", Condition.NEW)


def test_seller_texts(de: ProductsLocale) -> None:
    assert de.parse_stars(" 4.9 ") == Decimal("4.9")
    assert de.parse_stars("4,5") == Decimal("4.5")
    assert de.parse_stars("5") == Decimal(5)
    assert de.parse_stars("4.9 out of 5") is None
    assert de.parse_stars(None) is None
    assert de.parse_positive("(206117 ratings) 99% positive over last 12 months") == (99, "last 12 months")
    assert de.parse_positive("96% positive over lifetime") == (96, "lifetime")
    assert de.parse_positive("99% positive in the last 12 months (10217 ratings)") == (99, "last 12 months")
    assert de.parse_positive("Just launched") is None
    assert de.parse_positive(None) is None
    assert de.is_free(" FREE ")
    assert not de.is_free("€3.99")
    assert not de.is_free(None)
    assert de.parse_feedback_byline("By  Customer 1 on 7 December 2026.") == ("Customer 1", datetime.date(2026, 12, 7))
    assert de.parse_feedback_byline("By A. B. on December 7, 2026") == ("A. B.", datetime.date(2026, 12, 7))
    assert de.parse_feedback_byline("Anonymous") == (None, None)
    assert de.parse_feedback_byline(None) == (None, None)


def test_product_texts(de: ProductsLocale) -> None:
    assert de.parse_histogram_row("90 percent of reviews have 5 stars") == (5, 90)
    assert de.parse_histogram_row("0 percent of reviews have 1 star") == (1, 0)
    assert de.parse_histogram_row("5 stars") is None
    assert de.parse_histogram_row(None) is None
    assert de.brand_of_byline("Visit the  Anker Store") == "Anker"
    assert de.brand_of_byline("Brand: Amazon Basics") == "Amazon Basics"
    assert de.brand_of_byline("Anker") is None
    assert de.brand_of_byline(None) is None
    assert de.parse_best_sellers_rank("#1,234 in Electronics (See Top 100 in Electronics)") == BestSellersRank(
        1234, "Electronics"
    )
    assert de.parse_best_sellers_rank("7 in USB Cables") == BestSellersRank(7, "USB Cables")
    assert de.parse_best_sellers_rank("Not ranked") is None
    assert de.parse_best_sellers_rank(None) is None
    assert de.is_ships_from_and_sold_by("Ships from and sold by")
    assert de.is_ships_from_and_sold_by("Shipper / Seller")
    assert not de.is_ships_from_and_sold_by("Sold by")
    assert not de.is_ships_from_and_sold_by(None)


def test_parse_best_sellers_rank_without_number(de: ProductsLocale, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(de, "parse_int", lambda text: None)
    assert de.parse_best_sellers_rank("#7 in USB Cables") is None


@pytest.mark.parametrize(
    ("text", "date"),
    [
        ("3 December 2026", datetime.date(2026, 12, 3)),
        ("12 Mar. 2019", datetime.date(2019, 3, 12)),
        ("December 3, 2026", datetime.date(2026, 12, 3)),
        ("Sept 1, 2020", datetime.date(2020, 9, 1)),
        ("may 5, 2021", datetime.date(2021, 5, 5)),
        ("31 February 2026", None),
        ("3 Foo 2026", None),
        ("3 De 2026", None),
        ("yesterday", None),
        (None, None),
        ("", None),
    ],
)
def test_parse_date(de: ProductsLocale, text: str | None, date: datetime.date | None) -> None:
    assert de.parse_date(text) == date


def test_parse_review_date(de: ProductsLocale) -> None:
    assert de.parse_review_date("Reviewed in the United States on December 3, 2026") == (
        "the United States",
        datetime.date(2026, 12, 3),
    )
    assert de.parse_review_date("Reviewed in Germany on someday") == ("Germany", None)
    assert de.parse_review_date("Top review") == (None, None)
    assert de.parse_review_date(None) == (None, None)


@pytest.mark.parametrize(
    ("text", "count"),
    [
        ("One person found this helpful", 1),
        ("6 people found this helpful", 6),
        ("1,234 people found this helpful", 1234),
        ("Helpful", 0),
        (None, 0),
    ],
)
def test_parse_helpful_count(de: ProductsLocale, text: str | None, count: int) -> None:
    assert de.parse_helpful_count(text) == count
