"""A product page (``/dp/ASIN``)."""

import re
from collections.abc import Iterable
from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup, Tag
from bs4.element import NavigableString

from amazon_products.exceptions import PageStructureError
from amazon_products.locales.base import ProductsLocale, normalize_space
from amazon_products.models import Breadcrumb, Product, Variation, VariationOption
from amazon_products.parse import selectors
from amazon_products.parse.details import read_details
from amazon_products.parse.reviews import parse_reviews
from amazon_products.parse.search import ASIN, UNIT
from amazon_products.parse.util import attr_of, check_page, spoken_text_of, text_of

#: A saving in percent, e.g. ``-15%``.
PERCENT = re.compile(r"(\d+)\s*%")
#: An image of the product, e.g. ``…/images/I/71uvfb9TpWL._AC_SL1500_.jpg``. Groups: id, type.
IMAGE = re.compile(r"/images/I/(?P<id>[^./]+)\.(?:[^/]*\.)?(?P<type>jpe?g|png|gif|webp)$")
#: The URL of an image in full size.
IMAGE_URL = "https://m.media-amazon.com/images/I/{id}.{type}"


def parse_product_page(soup: BeautifulSoup, url: str, asin: str, base_url: str, locale: ProductsLocale) -> Product:
    """Parse a product page.

    :param asin: The ASIN of the requested product.
    :param base_url: The site's base URL, for the URLs of the product and the brand's store.
    :raises PageStructureError: If the page has no product title.
    """
    check_page(soup, url)
    title = text_of(soup.select_one(selectors.PRODUCT_TITLE))
    if title is None:
        raise PageStructureError("The page has no product title", url, selectors.PRODUCT_TITLE)
    product = Product(asin=asin, url=f"{base_url}/dp/{asin}", title=title, breadcrumbs=_breadcrumbs(soup))
    _read_prices(product, soup, locale)
    _read_offer(product, soup, locale)
    _read_ratings(product, soup, locale)
    read_details(product, soup, locale)
    product.store_url, byline_brand = _store(soup, base_url, locale)
    product.brand = product.brand or byline_brand
    product.features = _unique(text_of(tag) for tag in soup.select(selectors.PRODUCT_FEATURES))
    product.description = spoken_text_of(soup.select_one(selectors.PRODUCT_DESCRIPTION))
    product.variations = [_variation(row) for row in soup.select(selectors.PRODUCT_VARIATIONS)]
    product.images = _images(soup)
    product.reviews = parse_reviews(soup, locale)
    return product


def _read_prices(product: Product, soup: BeautifulSoup, locale: ProductsLocale) -> None:
    """The price, list price, savings, unit price, coupon, deal and promotions."""
    price = text_of(soup.select_one(selectors.PRODUCT_PRICE), separator="") or text_of(
        soup.select_one(selectors.PRODUCT_PRICE_FALLBACK)
    )
    product.price = locale.parse_money(price)
    if (list_price := soup.select_one(selectors.PRODUCT_LIST_PRICE)) is not None:
        product.list_price = locale.parse_money(text_of(list_price.select_one(selectors.PRICE_TEXT)))
        product.list_price_label = locale.list_price_label(
            text_of(list_price.select_one(selectors.PRODUCT_LIST_PRICE_LABEL))
        )
    savings = PERCENT.search(text_of(soup.select_one(selectors.PRODUCT_SAVINGS)) or "")
    product.savings_percent = int(savings.group(1)) if savings else None
    if (unit_price := soup.select_one(selectors.PRODUCT_UNIT_PRICE)) is not None:
        product.unit_price = locale.parse_money(text_of(unit_price.select_one(selectors.PRICE_TEXT)))
        unit = UNIT.search(text_of(unit_price) or "")
        product.unit = unit.group("unit") if unit else None
    product.coupon = _own_text(soup.select_one(selectors.PRODUCT_COUPON))
    product.deal = spoken_text_of(soup.select_one(selectors.PRODUCT_DEAL))
    # A promotion is its badge (e.g. "10% off") and its message (e.g. "on any 4 qualifying items")
    messages = soup.select(selectors.PRODUCT_PROMOTIONS)
    product.promotions = _unique(spoken_text_of(tag.parent, without_links=True) for tag in messages)


def _read_offer(product: Product, soup: BeautifulSoup, locale: ProductsLocale) -> None:
    """The availability, delivery and the offer in the buy box."""
    product.availability = spoken_text_of(soup.select_one(selectors.PRODUCT_AVAILABILITY))
    product.delivery = spoken_text_of(soup.select_one(selectors.PRODUCT_DELIVERY))
    product.fastest_delivery = spoken_text_of(soup.select_one(selectors.PRODUCT_FASTEST_DELIVERY))
    seller = soup.select_one(selectors.PRODUCT_SELLER)
    if seller is not None:
        product.sold_by = text_of(seller.select_one(selectors.PRODUCT_OFFER_TEXT))
    link = attr_of(soup.select_one(selectors.PRODUCT_SELLER_LINK), "href")
    product.seller_id = parse_qs(urlsplit(link).query).get("seller", [None])[0] if link else None
    ships_from = soup.select_one(selectors.PRODUCT_SHIPS_FROM)
    product.ships_from = text_of(ships_from.select_one(selectors.PRODUCT_OFFER_TEXT)) if ships_from else None
    if product.ships_from is None and seller is not None:
        label = text_of(seller.select_one(selectors.PRODUCT_OFFER_LABEL))
        product.ships_from = product.sold_by if locale.is_ships_from_and_sold_by(label) else None
    product.other_offers = spoken_text_of(soup.select_one(selectors.PRODUCT_OTHER_OFFERS))


def _read_ratings(product: Product, soup: BeautifulSoup, locale: ProductsLocale) -> None:
    """The rating, the number of ratings and the histogram, sales and badges."""
    product.rating = locale.parse_rating(text_of(soup.select_one(selectors.PRODUCT_RATING)))
    count = text_of(soup.select_one(selectors.PRODUCT_RATING_COUNT))
    product.rating_count = locale.parse_int((count or "").strip("()")) or locale.parse_rating_count(count)
    for row in soup.select(selectors.PRODUCT_HISTOGRAM_ROW):
        label = row.select_one(selectors.PRODUCT_HISTOGRAM_LABEL)
        share = locale.parse_histogram_row(attr_of(label, "aria-label") or text_of(label))
        if share is not None:
            product.rating_histogram.setdefault(*share)
    product.bought_past_month = text_of(soup.select_one(selectors.PRODUCT_BOUGHT_PAST_MONTH))
    product.badges = _unique(text_of(tag) for selector in selectors.PRODUCT_BADGES for tag in soup.select(selector))


def _store(soup: BeautifulSoup, base_url: str, locale: ProductsLocale) -> tuple[str | None, str | None]:
    """The URL of the brand's store, without tracking values, and the brand as the link names it."""
    for selector in selectors.PRODUCT_BYLINE:
        if (link := soup.select_one(selector)) is not None:
            href = attr_of(link, "href")
            url = urljoin(base_url, urlsplit(href).path) if href else None
            return url, locale.brand_of_byline(text_of(link))
    return None, None


def _breadcrumbs(soup: BeautifulSoup) -> list[Breadcrumb]:
    breadcrumbs: list[Breadcrumb] = []
    for link in soup.select(selectors.PRODUCT_BREADCRUMBS):
        if (name := text_of(link)) is None:
            continue
        href = attr_of(link, "href")
        node = parse_qs(urlsplit(href).query).get("node", [None])[0] if href else None
        breadcrumbs.append(Breadcrumb(name, node))
    return breadcrumbs


def _variation(row: Tag) -> Variation:
    """A dimension of the variations, e.g. ``Size Name: 1,8m`` with its options."""
    key = (attr_of(row, "id") or "").removeprefix(selectors.PRODUCT_VARIATIONS_ID_PREFIX)
    name, _, selected = (text_of(row.select_one(selectors.PRODUCT_VARIATION_TITLE)) or key).partition(":")
    variation = Variation(key=key, name=name.strip(), selected=selected.strip() or None)
    for option in row.select(selectors.PRODUCT_VARIATION_OPTION):
        asin = attr_of(option, "data-asin")
        if not asin or not ASIN.fullmatch(asin) or any(known.asin == asin for known in variation.options):
            continue
        label = attr_of(option.select_one(selectors.PRODUCT_VARIATION_OPTION_IMAGE), "alt") or text_of(option)
        variation.options.append(
            VariationOption(
                asin=asin,
                label=label or asin,
                selected=attr_of(option, "data-initiallyselected") == "true",
                available=attr_of(option, "data-initiallyunavailable") != "true",
            )
        )
    return variation


def _images(soup: BeautifulSoup) -> list[str]:
    """The URLs of the images in full size, the main image first."""
    main = soup.select_one(selectors.PRODUCT_MAIN_IMAGE)
    sources = [attr_of(main, "data-old-hires"), attr_of(main, "src")]
    sources.extend(attr_of(image, "src") for image in soup.select(selectors.PRODUCT_IMAGES))
    images = (IMAGE.search(source) for source in sources if source)
    return _unique(IMAGE_URL.format(id=image.group("id"), type=image.group("type")) for image in images if image)


def _own_text(tag: Tag | None) -> str | None:
    """The text of a tag without that of its children, e.g. ``Apply 20% voucher`` without the links after it.

    Comments are left out; scripts and styles are children.
    """
    if tag is None:
        return None
    texts = (text for text in tag.find_all(string=True, recursive=False) if type(text) is NavigableString)
    return normalize_space(" ".join(texts)).strip(" |") or None


def _unique(texts: Iterable[str | None]) -> list[str]:
    """The texts that are not empty, each once, in their order."""
    return list(dict.fromkeys(text for text in texts if text))
