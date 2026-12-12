import re
from typing import ClassVar

from amazon_products.locales.base import ProductsLocale
from amazon_products.models import Condition


class EnglishProductsLocale(ProductsLocale):
    """The pages in English, on every site that offers them."""

    RATING_RE = re.compile(r"(?P<rating>\d+(?:\.\d+)?) out of 5(?: stars|$)")
    RATING_COUNT_RE = re.compile(r"(?P<count>[\d,]+) (?:global )?ratings?\b")
    TOTAL_RESULTS_RE = re.compile(r"(?P<over>over )?(?P<count>[\d,]+) results?\b")
    BOUGHT_PAST_MONTH_RE = re.compile(r"\bbought in past month\b")
    CONDITION_LABELS: ClassVar[dict[Condition, list[str]]] = {
        Condition.NEW: ["new"],
        Condition.USED: ["used"],
        Condition.RENEWED: ["renewed", "refurbished"],
    }

    HISTOGRAM_RE = re.compile(r"(?P<percent>\d+)(?: percent|%) of reviews have (?P<stars>[1-5]) stars?")
    BYLINE_RES: ClassVar[list[re.Pattern[str]]] = [
        re.compile(r"Visit the (?P<brand>.+) Store"),
        re.compile(r"Brand: (?P<brand>.+)"),
    ]
    BRAND_DETAILS: ClassVar[list[str]] = ["Brand", "Brand Name"]
    BEST_SELLERS_RANK_DETAIL = "Best Sellers Rank"
    BEST_SELLERS_RANK_RE = re.compile(r"#?(?P<rank>[\d,]+) in (?P<category>[^(]+)")
    DATE_FIRST_AVAILABLE_DETAIL = "Date First Available"
    CUSTOMER_REVIEWS_DETAIL = "Customer Reviews"
    SHIPS_FROM_AND_SOLD_BY_LABELS: ClassVar[list[str]] = ["shipper / seller", "ships from and sold by"]
    REVIEW_DATE_RE = re.compile(r"Reviewed in (?P<country>.+?) on (?P<date>.+)")
    REVIEW_COUNT_RE = re.compile(r"(?P<count>[\d,]+) (?:matching )?customer reviews?\b")
    HELPFUL_RE = re.compile(r"(?P<count>[\d,]+|one) (?:person|people) found this helpful", re.IGNORECASE)
    ONE = "one"
    DATE_RES: ClassVar[list[re.Pattern[str]]] = [
        # 3 December 2026, 12 Mar. 2019
        re.compile(r"(?P<day>\d{1,2}) (?P<month>[A-Za-z]+)\.? (?P<year>\d{4})"),
        # December 3, 2026, Mar 12, 2019
        re.compile(r"(?P<month>[A-Za-z]+)\.? (?P<day>\d{1,2}), (?P<year>\d{4})"),
    ]
    MONTHS: ClassVar[list[str]] = [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ]

    POSITIVE_RE = re.compile(r"(?P<percent>\d+)% positive (?:over|in) (?:the )?(?P<period>[^()]*[^()\s])\s*(?:\(|$)")
    FREE_TEXTS: ClassVar[list[str]] = ["free"]
    FEEDBACK_BYLINE_RE = re.compile(r"By (?P<author>.+) on (?P<date>.*[^.])\.?")

    AMOUNT_RE = re.compile(r"(-?(?:\d{1,3}(?:,\d{3})+|\d+))(?:\.(\d{1,2}))?")
    THOUSANDS_SEPARATOR = ","
