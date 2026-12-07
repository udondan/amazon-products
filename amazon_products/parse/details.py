"""The technical details and product information of a product page."""

import re

from bs4 import BeautifulSoup, Tag

from amazon_products.locales.base import ProductsLocale
from amazon_products.models import Product
from amazon_products.parse import selectors
from amazon_products.parse.util import spoken_text_of, text_of

#: The end of the name of a product detail in a list: the colon and the direction marks around it.
DETAIL_NAME_END = re.compile(r"[\s:\u200e\u200f]+$")


def read_details(product: Product, soup: BeautifulSoup, locale: ProductsLocale) -> None:
    """The technical details and product information, with the fields that are read from them."""
    for name, value in _detail_cells(soup):
        if name in product.details or name == locale.CUSTOMER_REVIEWS_DETAIL:
            continue
        if name == locale.BEST_SELLERS_RANK_DETAIL:
            items = value.select(selectors.PRODUCT_BEST_SELLERS_RANK) or [value]
            ranks = (locale.parse_best_sellers_rank(text_of(item)) for item in items)
            product.best_sellers_rank = [rank for rank in ranks if rank is not None]
        elif (text := spoken_text_of(value)) is not None:
            product.details[name] = text
            if name == locale.DATE_FIRST_AVAILABLE_DETAIL:
                product.date_first_available = locale.parse_date(text)
            elif name in locale.BRAND_DETAILS and product.brand is None:
                product.brand = text


def _detail_cells(soup: BeautifulSoup) -> list[tuple[str, Tag]]:
    """The name and the element of the value of every product detail, of the tables and of the list."""
    cells: list[tuple[str, Tag]] = []
    for row in soup.select(selectors.PRODUCT_DETAIL_ROWS):
        found = row.find_all(["th", "td"], recursive=False)
        if len(found) >= 2 and (key := text_of(found[0])):
            cells.append((key, found[1]))
    for item in soup.select(selectors.PRODUCT_DETAIL_BULLETS):
        name = item.select_one(selectors.PRODUCT_DETAIL_BULLET_NAME)
        value = name.find_next_sibling("span") if name is not None else None
        if (key := DETAIL_NAME_END.sub("", text_of(name) or "")) and isinstance(value, Tag):
            cells.append((key, value))
    return cells
