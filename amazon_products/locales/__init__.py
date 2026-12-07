from urllib.parse import urlparse

from amazonauth.region_data import REGION_SITES

from amazon_products.exceptions import ProductsError
from amazon_products.locales.base import ProductsLocale
from amazon_products.locales.en import EnglishProductsLocale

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


def tld_of(domain_or_url: str) -> str:
    """The TLD suffix of a site, e.g. ``de`` for ``amazon.de`` or ``https://www.amazon.de``."""
    host = urlparse(domain_or_url).hostname if "://" in domain_or_url else domain_or_url
    host = (host or "").lower()
    if "amazon." not in host:
        raise ProductsError(f"{domain_or_url!r} is not an Amazon site.")
    return host.split("amazon.", 1)[1]


def get_locale(domain_or_url: str) -> ProductsLocale:
    """The locale of a site, given by domain (``amazon.de``) or base URL (``https://www.amazon.de``).

    Every site that offers its pages in English is supported, as amazon-auth requests them in English.

    :raises ProductsError: If the site is not known or offers no English pages.
    """
    tld = tld_of(domain_or_url)
    site = REGION_SITES.get(tld)
    if site is None or tld not in SITE_CURRENCIES:
        raise ProductsError(f"amazon.{tld} is not a known Amazon site.")
    if not site.english_locale:
        raise ProductsError(f"amazon.{tld} does not offer its pages in English, which is the only language supported.")
    return EnglishProductsLocale(SITE_CURRENCIES[tld], site.currency_symbol)


__all__ = ["SITE_CURRENCIES", "EnglishProductsLocale", "ProductsLocale", "get_locale", "tld_of"]
