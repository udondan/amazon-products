import logging
import re
from decimal import Decimal, InvalidOperation
from typing import ClassVar

from amazon_products.models import Condition, Money

logger = logging.getLogger(__name__)

#: ISO 4217 codes of currency symbols that name one currency only. ``$`` and others stand for the site's currency.
CURRENCY_SYMBOLS = {"€": "EUR", "£": "GBP"}


def normalize_space(text: str) -> str:
    """Collapse all whitespace, including non-breaking spaces, into single spaces."""
    return re.sub(r"\s+", " ", text).strip()


class ProductsLocale:
    """Texts and formats of the pages in one language.

    A language is supported by a subclass that sets the class attributes. The currency is the site's, so one
    subclass serves every site that shows its pages in that language, see
    :func:`amazon_products.locales.get_locale`.

    :param currency: ISO 4217 code of the site's currency.
    :param currency_symbol: The symbol the site shows its prices with.
    """

    #: Average rating, e.g. "4.6 out of 5 stars". Group: rating.
    RATING_RE: ClassVar[re.Pattern[str]]
    #: Number of ratings, e.g. "15,658 ratings". Group: count.
    RATING_COUNT_RE: ClassVar[re.Pattern[str]]
    #: Number of results, e.g. "1-24 of over 1,000 results for". Groups: over (optional), count.
    TOTAL_RESULTS_RE: ClassVar[re.Pattern[str]]
    #: Sales of the past month, e.g. "3K+ bought in past month".
    BOUGHT_PAST_MONTH_RE: ClassVar[re.Pattern[str]]
    #: Labels of the options of the condition filter, lower case, matched as prefix.
    CONDITION_LABELS: ClassVar[dict[Condition, list[str]]]
    #: Text of the label of a crossed-out price that is not part of the label, e.g. the trailing colon.
    LIST_PRICE_LABEL_NOISE: ClassVar[str] = ":"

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
        match = self.RATING_RE.search(normalize_space(text)) if text else None
        return Decimal(match.group("rating").replace(",", ".")) if match else None

    def parse_rating_count(self, text: str | None) -> int | None:
        match = self.RATING_COUNT_RE.search(normalize_space(text)) if text else None
        return self.parse_int(match.group("count")) if match else None

    def parse_total_results(self, text: str | None) -> tuple[int, bool] | None:
        """The number of results and whether it is a lower bound only."""
        match = self.TOTAL_RESULTS_RE.search(normalize_space(text)) if text else None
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
