import re
from typing import ClassVar

from amazon_products.locales.base import ProductsLocale
from amazon_products.models import Condition


class GermanProductsLocale(ProductsLocale):
    """The pages in German, on amazon.de."""

    RATING_RE = re.compile(r"(?P<rating>\d+(?:[.,]\d+)?) von 5(?: Sternen|$)")
    RATING_COUNT_RE = re.compile(r"(?P<count>[\d.]+) (?:globale )?Bewertung(?:en)?\b")
    TOTAL_RESULTS_RE = re.compile(r"(?P<over>mehr als )?(?P<count>[\d.]+) Ergebnis(?:se|sen)?\b")
    BOUGHT_PAST_MONTH_RE = re.compile(r"\bim letzten Monat\b")
    CONDITION_LABELS: ClassVar[dict[Condition, list[str]]] = {
        Condition.NEW: ["neu"],
        Condition.USED: ["gebraucht"],
        Condition.RENEWED: ["generalüberholt", "erneuert", "renewed"],
    }

    HISTOGRAM_RE = re.compile(
        r"(?P<percent>\d+)(?: Prozent| ?%) der (?:Bewertungen|Rezensionen) haben (?P<stars>[1-5]) Sterne?n?"
    )
    BYLINE_RES: ClassVar[list[re.Pattern[str]]] = [
        re.compile(r"Besuche den (?P<brand>.+?)[- ]Store"),
        re.compile(r"Marke: (?P<brand>.+)"),
    ]
    BRAND_DETAILS: ClassVar[list[str]] = ["Marke", "Markenname"]
    BEST_SELLERS_RANK_DETAIL = "Amazon Bestseller-Rang"
    BEST_SELLERS_RANK_RE = re.compile(r"(?:Nr\. ?)?(?P<rank>[\d.]+) in (?P<category>[^(]+)")
    DATE_FIRST_AVAILABLE_DETAIL = "Im Angebot von Amazon.de seit"
    CUSTOMER_REVIEWS_DETAIL = "Durchschnittliche Kundenbewertung"
    SHIPS_FROM_AND_SOLD_BY_LABELS: ClassVar[list[str]] = ["versender / verkäufer", "versand und verkauf durch"]
    REVIEW_DATE_RE = re.compile(r"Bewertet in (?:(?:der|den|dem) )?(?P<country>.+?) am (?P<date>.+)")
    REVIEW_COUNT_RE = re.compile(r"(?P<count>[\d.]+) (?:\w+ )?Kundenrezension(?:en)?\b")
    HELPFUL_RE = re.compile(
        r"(?P<count>[\d.]+|eine) Person(?:en)? fand(?:en)? (?:diese Informationen|dies) hilfreich", re.IGNORECASE
    )
    ONE = "eine"
    DATE_RES: ClassVar[list[re.Pattern[str]]] = [
        # 3. Dezember 2026, 12. Okt. 2019
        re.compile(r"(?P<day>\d{1,2})\. ?(?P<month>[^\W\d_]+)\.? (?P<year>\d{4})"),
    ]
    MONTHS: ClassVar[list[str]] = [
        "Januar",
        "Februar",
        "März",
        "April",
        "Mai",
        "Juni",
        "Juli",
        "August",
        "September",
        "Oktober",
        "November",
        "Dezember",
    ]

    POSITIVE_RE = re.compile(
        r"(?P<percent>\d+) ?% positiv(?:e Bewertungen)? (?:(?:in|über|während) (?:den |die |der )?)?"
        r"(?P<period>[^()]*[^()\s])\s*(?:\(|$)"
    )
    FREE_TEXTS: ClassVar[list[str]] = ["gratis", "kostenlos", "kostenfrei"]
    FEEDBACK_BYLINE_RE = re.compile(r"Von (?P<author>.+) am (?P<date>.*[^.])\.?")

    AMOUNT_RE = re.compile(r"(-?(?:\d{1,3}(?:\.\d{3})+|\d+))(?:,(\d{1,2}))?")
    THOUSANDS_SEPARATOR = "."
