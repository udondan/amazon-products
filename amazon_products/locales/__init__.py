from dataclasses import dataclass
from urllib.parse import urlparse

from amazonauth.region_data import REGION_SITES, RegionSite

from amazon_products.exceptions import ProductsError
from amazon_products.locales.base import ProductsLocale
from amazon_products.locales.de import GermanProductsLocale
from amazon_products.locales.en import EnglishProductsLocale
from amazon_products.models import Language

#: ISO 4217 code of the currency of each Amazon site, keyed by the TLD suffix that follows ``amazon.``.
#:
#: amazon-auth only knows the symbol a site shows its prices with, and ``$`` alone does not tell US, Canadian and
#: Australian dollars apart.
SITE_CURRENCIES: dict[str, str] = {
    "ae": "AED",
    "ca": "CAD",
    "co.jp": "JPY",
    "co.uk": "GBP",
    "co.za": "ZAR",
    "com": "USD",
    "com.au": "AUD",
    "com.be": "EUR",
    "com.br": "BRL",
    "com.mx": "MXN",
    "com.tr": "TRY",
    "de": "EUR",
    "eg": "EGP",
    "es": "EUR",
    "fr": "EUR",
    "ie": "EUR",
    "in": "INR",
    "it": "EUR",
    "nl": "EUR",
    "pl": "PLN",
    "sa": "SAR",
    "se": "SEK",
    "sg": "SGD",
}

#: The own language of the sites whose pages are supported in it, as the locale of their language cookie, keyed by
#: TLD suffix. On the sites whose own language is English, it is the same English as amazon-auth's.
NATIVE_LOCALES: dict[str, str] = {
    "ca": "en_CA",
    "co.uk": "en_GB",
    "co.za": "en_ZA",
    "com": "en_US",
    "com.au": "en_AU",
    "de": "de_DE",
    "ie": "en_IE",
    "in": "en_IN",
    "sg": "en_SG",
}

#: The locale of the pages in each language, keyed by language code.
LOCALES: dict[str, type[ProductsLocale]] = {
    "de": GermanProductsLocale,
    "en": EnglishProductsLocale,
}


@dataclass(frozen=True)
class NativeLanguage:
    """The own language of a site, as :attr:`~amazon_products.models.Language.NATIVE` requests it."""

    #: The locale of the language cookie, e.g. ``de_DE``.
    locale: str
    #: The site's language cookie, e.g. ``lc-acbde``.
    cookie: str

    @property
    def code(self) -> str:
        """The code of the language, e.g. ``de``."""
        return self.locale.split("_")[0]

    @property
    def accept_language(self) -> str:
        """The ``Accept-Language`` header of the language, e.g. ``de-DE,de;q=0.9``."""
        return f"{self.locale.replace('_', '-')},{self.code};q=0.9"


def tld_of(domain_or_url: str) -> str:
    """The TLD suffix of a site, e.g. ``de`` for ``amazon.de`` or ``https://www.amazon.de``."""
    host = urlparse(domain_or_url).hostname if "://" in domain_or_url else domain_or_url
    host = (host or "").lower()
    if "amazon." not in host:
        raise ProductsError(f"{domain_or_url!r} is not an Amazon site.")
    return host.split("amazon.", 1)[1]


def _site(tld: str) -> RegionSite:
    site = REGION_SITES.get(tld)
    if site is None or tld not in SITE_CURRENCIES:
        raise ProductsError(f"amazon.{tld} is not a known Amazon site.")
    return site


def native_language_of(domain_or_url: str) -> NativeLanguage:
    """The own language of a site, given by domain (``amazon.de``) or base URL (``https://www.amazon.de``).

    :raises ProductsError: If the site is not known or its own language is not supported.
    """
    tld = tld_of(domain_or_url)
    site = _site(tld)
    locale = NATIVE_LOCALES.get(tld)
    if locale is None or not site.language_cookie:
        sites = ", ".join(f"amazon.{tld}" for tld in sorted(NATIVE_LOCALES))
        raise ProductsError(
            f"The own language of amazon.{tld} is not supported, only English is. "
            f"The sites supported in their own language are: {sites}."
        )
    return NativeLanguage(locale, site.language_cookie)


def get_locale(domain_or_url: str, language: Language = Language.ENGLISH) -> ProductsLocale:
    """The locale of a site, given by domain (``amazon.de``) or base URL (``https://www.amazon.de``).

    In English, every site that offers its pages in English is supported, as amazon-auth requests them in English.
    In the site's own language, the sites of :data:`NATIVE_LOCALES` are.

    :raises ProductsError: If the site is not known or its pages are not supported in the language.
    """
    tld = tld_of(domain_or_url)
    site = _site(tld)
    if language is Language.NATIVE:
        code = native_language_of(domain_or_url).code
    elif site.english_locale:
        code = "en"
    else:
        raise ProductsError(f"amazon.{tld} does not offer its pages in English.")
    return LOCALES[code](SITE_CURRENCIES[tld], site.currency_symbol)


__all__ = [
    "LOCALES",
    "NATIVE_LOCALES",
    "SITE_CURRENCIES",
    "EnglishProductsLocale",
    "GermanProductsLocale",
    "NativeLanguage",
    "ProductsLocale",
    "get_locale",
    "native_language_of",
    "tld_of",
]
