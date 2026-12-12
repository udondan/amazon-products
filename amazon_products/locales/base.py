import datetime
import logging
import re
from decimal import Decimal, InvalidOperation
from typing import ClassVar

from amazon_products.models import BestSellersRank, Condition, Money

logger = logging.getLogger(__name__)

#: ISO 4217 codes of currency symbols that name one currency only. ``$`` and others stand for the site's currency.
CURRENCY_SYMBOLS = {"€": "EUR", "£": "GBP"}


def normalize_space(text: str) -> str:
    """Collapse all whitespace, including non-breaking spaces, into single spaces."""
    return re.sub(r"\s+", " ", text).strip()


def _search(pattern: re.Pattern[str], text: str | None) -> re.Match[str] | None:
    """The first match of ``pattern`` in ``text`` with its spaces normalized, ``None`` if there is no text."""
    return pattern.search(normalize_space(text)) if text else None


def _fullmatch(pattern: re.Pattern[str], text: str | None) -> re.Match[str] | None:
    """The match of ``pattern`` with all of ``text`` with its spaces normalized, ``None`` if there is no text."""
    return pattern.fullmatch(normalize_space(text)) if text else None


class ProductsLocale:
    """Texts and formats of the pages in one language.

    A language is supported by a subclass that sets the class attributes. The currency is the site's, so one
    subclass serves every site that shows its pages in that language, see
    :func:`amazon_products.locales.get_locale`.

    :param currency: ISO 4217 code of the site's currency.
    :param currency_symbol: The symbol the site shows its prices with.
    """

    #: Average rating, e.g. "4.6 out of 5 stars" or "4.8 out of 5". Group: rating.
    RATING_RE: ClassVar[re.Pattern[str]]
    #: Number of ratings, e.g. "15,658 ratings" or "8,886 global ratings". Group: count.
    RATING_COUNT_RE: ClassVar[re.Pattern[str]]
    #: Number of results, e.g. "1-24 of over 1,000 results for". Groups: over (optional), count.
    TOTAL_RESULTS_RE: ClassVar[re.Pattern[str]]
    #: Sales of the past month, e.g. "3K+ bought in past month".
    BOUGHT_PAST_MONTH_RE: ClassVar[re.Pattern[str]]
    #: Labels of the options of the condition filter, lower case, matched as prefix.
    CONDITION_LABELS: ClassVar[dict[Condition, list[str]]]
    #: Text of the label of a crossed-out price that is not part of the label, e.g. the trailing colon.
    LIST_PRICE_LABEL_NOISE: ClassVar[str] = ":"

    #: A row of the rating histogram, e.g. "90 percent of reviews have 5 stars" or "90% of reviews have 5 stars".
    #: Groups: percent, stars.
    HISTOGRAM_RE: ClassVar[re.Pattern[str]]
    #: The link to the brand, e.g. "Visit the Anker Store". Group: brand.
    BYLINE_RES: ClassVar[list[re.Pattern[str]]]
    #: Names of the product detail that holds the brand.
    BRAND_DETAILS: ClassVar[list[str]]
    #: Names of product details that are read into fields of their own.
    BEST_SELLERS_RANK_DETAIL: ClassVar[str]
    DATE_FIRST_AVAILABLE_DETAIL: ClassVar[str]
    CUSTOMER_REVIEWS_DETAIL: ClassVar[str]
    #: A rank of the best sellers, e.g. "#2 in USB Cables". Groups: rank, category.
    BEST_SELLERS_RANK_RE: ClassVar[re.Pattern[str]]
    #: Labels of the seller in the buy box that say it ships the product too, lower case.
    SHIPS_FROM_AND_SOLD_BY_LABELS: ClassVar[list[str]]
    #: The date line of a review, e.g. "Reviewed in Germany on 3 December 2026". Groups: country, date.
    REVIEW_DATE_RE: ClassVar[re.Pattern[str]]
    #: The number of reviews that match the filters, e.g. "256 matching customer reviews". Group: count.
    REVIEW_COUNT_RE: ClassVar[re.Pattern[str]]
    #: Helpful votes of a review, e.g. "3 people found this helpful". Group: count, a number or :attr:`ONE`.
    HELPFUL_RE: ClassVar[re.Pattern[str]]
    ONE: ClassVar[str]
    #: Date formats. Groups: day, month (a name of :attr:`MONTHS` or its first three letters), year.
    DATE_RES: ClassVar[list[re.Pattern[str]]]
    MONTHS: ClassVar[list[str]]
    #: The share of positive ratings of a seller, e.g. "96% positive over last 12 months". Groups: percent,
    #: period.
    POSITIVE_RE: ClassVar[re.Pattern[str]]
    #: Prices of a free delivery, lower case.
    FREE_TEXTS: ClassVar[list[str]]
    #: The author and date of a seller's feedback, e.g. "By Alex on 7 December 2026.". Groups: author, date.
    FEEDBACK_BYLINE_RE: ClassVar[re.Pattern[str]]

    #: Amount pattern without currency, e.g. "1,234.56". Groups: integer part, decimals (optional).
    AMOUNT_RE: ClassVar[re.Pattern[str]]
    #: Thousands separator of :attr:`AMOUNT_RE`.
    THOUSANDS_SEPARATOR: ClassVar[str]

    def __init__(self, currency: str, currency_symbol: str | None = None) -> None:
        #: ISO 4217 code of the site's currency.
        self.currency = currency
        self.currency_symbol = currency_symbol

    def parse_int(self, text: str | None) -> int | None:
        """An integer such as ``15,658``, ``None`` if ``text`` is no such number."""
        if not text:
            return None
        value = normalize_space(text).replace(self.THOUSANDS_SEPARATOR, "")
        return int(value) if value.isdigit() else None

    def parse_amount(self, text: str | None) -> Decimal | None:
        """Parse an amount such as ``1,234.56``. The text must contain nothing else."""
        if not text:
            return None
        match = self.AMOUNT_RE.fullmatch(normalize_space(text).replace(" ", ""))
        if not match:
            logger.warning(f"Amount {text!r} was not recognized, so it was not parsed.")
            return None
        integer, decimals = match.group(1), match.group(2) or "0"
        try:
            return Decimal(f"{integer.replace(self.THOUSANDS_SEPARATOR, '')}.{decimals}")
        except InvalidOperation:  # pragma: no cover, the pattern only matches digits
            return None

    def parse_money(self, text: str | None) -> Money | None:
        """Parse a price such as ``€1,234.56`` or ``EUR 12.97``, in the currency it states."""
        if not text:
            return None
        text = normalize_space(text)
        symbol = normalize_space(re.sub(r"[\d.,\s-]+", " ", text))
        value = self.parse_amount(text.replace(symbol, "") if symbol else text)
        if value is None:
            return None
        return Money(value, self.currency_of(symbol))

    def currency_of(self, symbol: str) -> str:
        """The ISO 4217 code of a currency as a price shows it: as code (``EUR``) or symbol (``€``)."""
        if re.fullmatch(r"[A-Z]{3}", symbol):
            return symbol
        return CURRENCY_SYMBOLS.get(symbol, self.currency)

    def parse_rating(self, text: str | None) -> Decimal | None:
        match = _search(self.RATING_RE, text)
        return Decimal(match.group("rating").replace(",", ".")) if match else None

    def parse_rating_count(self, text: str | None) -> int | None:
        match = _search(self.RATING_COUNT_RE, text)
        return self.parse_int(match.group("count")) if match else None

    def parse_review_count(self, text: str | None) -> int | None:
        match = _search(self.REVIEW_COUNT_RE, text)
        return self.parse_int(match.group("count")) if match else None

    def parse_total_results(self, text: str | None) -> tuple[int, bool] | None:
        """The number of results and whether it is a lower bound only."""
        match = _search(self.TOTAL_RESULTS_RE, text)
        if not match:
            return None
        count = self.parse_int(match.group("count"))
        return (count, bool(match.group("over"))) if count is not None else None

    def list_price_label(self, text: str | None) -> str | None:
        """The label of a crossed-out price without its trailing colon, e.g. ``RRP``."""
        if not text:
            return None
        return normalize_space(text).rstrip(self.LIST_PRICE_LABEL_NOISE).strip() or None

    def is_bought_past_month(self, text: str) -> bool:
        return self.BOUGHT_PAST_MONTH_RE.search(normalize_space(text)) is not None

    def is_condition(self, label: str, condition: Condition) -> bool:
        label = normalize_space(label).lower()
        return any(label.startswith(text) for text in self.CONDITION_LABELS[condition])

    def parse_histogram_row(self, text: str | None) -> tuple[int, int] | None:
        """The stars and their share in percent of a row of the rating histogram."""
        match = _search(self.HISTOGRAM_RE, text)
        return (int(match.group("stars")), int(match.group("percent"))) if match else None

    def brand_of_byline(self, text: str | None) -> str | None:
        """The brand of the link to it, e.g. ``Anker`` of ``Visit the Anker Store``."""
        if not text:
            return None
        text = normalize_space(text)
        matches = (pattern.fullmatch(text) for pattern in self.BYLINE_RES)
        return next((match.group("brand").strip() for match in matches if match), None)

    def parse_best_sellers_rank(self, text: str | None) -> BestSellersRank | None:
        match = _search(self.BEST_SELLERS_RANK_RE, text)
        if not match:
            return None
        rank = self.parse_int(match.group("rank"))
        return BestSellersRank(rank, match.group("category").strip()) if rank is not None else None

    def is_ships_from_and_sold_by(self, label: str | None) -> bool:
        return bool(label) and normalize_space(label or "").lower() in self.SHIPS_FROM_AND_SOLD_BY_LABELS

    def parse_date(self, text: str | None) -> datetime.date | None:
        """A date such as ``3 December 2026`` or ``Dec 3, 2026``."""
        if not text:
            return None
        text = normalize_space(text)
        for pattern in self.DATE_RES:
            if (match := pattern.fullmatch(text)) and (month := self._month(match.group("month"))):
                try:
                    return datetime.date(int(match.group("year")), month, int(match.group("day")))
                except ValueError:
                    break
        logger.warning(f"Date {text!r} was not recognized, so it was not parsed.")
        return None

    def _month(self, name: str) -> int | None:
        name = name.lower()
        months = [month.lower() for month in self.MONTHS]
        if name in months:
            return months.index(name) + 1
        prefixes = [month[:3] for month in months]
        return prefixes.index(name[:3]) + 1 if len(name) >= 3 and name[:3] in prefixes else None

    def parse_review_date(self, text: str | None) -> tuple[str | None, datetime.date | None]:
        """The country and date of a review, e.g. of ``Reviewed in Germany on 3 December 2026``."""
        match = _fullmatch(self.REVIEW_DATE_RE, text)
        if not match:
            return None, None
        return match.group("country"), self.parse_date(match.group("date"))

    def parse_stars(self, text: str | None) -> Decimal | None:
        """A number of stars such as ``4.9`` (or ``4,9``), with nothing else."""
        match = re.fullmatch(r"\d(?:[.,]\d+)?", normalize_space(text)) if text else None
        return Decimal(match.group().replace(",", ".")) if match else None

    def parse_positive(self, text: str | None) -> tuple[int, str] | None:
        """The share of positive ratings in percent and its period, e.g. ``(96, "last 12 months")``."""
        match = _search(self.POSITIVE_RE, text)
        return (int(match.group("percent")), match.group("period").strip()) if match else None

    def is_free(self, text: str | None) -> bool:
        return bool(text) and normalize_space(text or "").lower() in self.FREE_TEXTS

    def parse_feedback_byline(self, text: str | None) -> tuple[str | None, datetime.date | None]:
        """The author and date of a seller's feedback, e.g. of ``By Alex on 7 December 2026.``."""
        match = _fullmatch(self.FEEDBACK_BYLINE_RE, text)
        if not match:
            return None, None
        return match.group("author"), self.parse_date(match.group("date"))

    def parse_helpful_count(self, text: str | None) -> int:
        """The helpful votes of a review, 0 if it states none."""
        match = _search(self.HELPFUL_RE, text)
        if not match:
            return 0
        count = match.group("count")
        return 1 if count.lower() == self.ONE else self.parse_int(count) or 0
