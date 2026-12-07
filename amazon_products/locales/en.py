import re
from typing import ClassVar

from amazon_products.locales.base import ProductsLocale
from amazon_products.models import Condition


class EnglishProductsLocale(ProductsLocale):
    """The pages in English, on every site that offers them."""

    RATING_RE = re.compile(r"(?P<rating>\d+(?:\.\d+)?) out of 5 stars")
    RATING_COUNT_RE = re.compile(r"(?P<count>[\d,]+) ratings?\b")
    TOTAL_RESULTS_RE = re.compile(r"(?P<over>over )?(?P<count>[\d,]+) results?\b")
    BOUGHT_PAST_MONTH_RE = re.compile(r"\bbought in past month\b")
    CONDITION_LABELS: ClassVar[dict[Condition, list[str]]] = {
        Condition.NEW: ["new"],
        Condition.USED: ["used"],
        Condition.RENEWED: ["renewed", "refurbished"],
    }

    AMOUNT_RE = re.compile(r"(-?(?:\d{1,3}(?:,\d{3})+|\d+))(?:\.(\d{1,2}))?")
    THOUSANDS_SEPARATOR = ","
