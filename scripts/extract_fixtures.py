#!/usr/bin/env python
"""Reduce raw search results, product, reviews, offers and seller pages to test fixtures without personal data.

A raw page, e.g. from ``amazon-products --debug``, holds the name and address of a signed-in customer, the products
they bought, session tokens and tracking IDs. Instead of replacing those, this script builds a new page from the parts
the parser reads, and leaves out everything else. Of a search results page:

* the departments of the search box (``#searchDropdownBox``) and the sort orders (``#s-result-sort-select``)
* the filters (``#s-refinements``)
* the result count (``s-result-info-bar``)
* the search results, without the "Purchased …" badges
* the link to the next page

Of a product page (one with ``#productTitle``): the parts of :data:`PRODUCT_PARTS`, i.e. title, brand, categories,
prices, the buy box without the delivery address, ratings, features, details, variations, images and the reviews.
The names of the reviewers are replaced by ``Reviewer 1``, ``Reviewer 2`` and so on, their profile links dropped.

Of a page of all offers (one with ``#aod-container``): the title, the offer count and the offers, without the hidden
fields of the add-to-cart buttons. Of the profile of a seller (one with ``#seller-name``): the parts of
:data:`SELLER_PARTS`. The names in the feedback bylines are replaced by ``Customer 1``, ``Customer 2`` and so on,
and e-mail addresses and phone numbers, which may be those of a person, by placeholders.

Of the page of all reviews of a product (one with ``#cm_cr-review_list``): the parts of :data:`REVIEWS_PARTS`, the
reviews and the button to the next page. The settings of the page, which hold the customer's ID and a token, are
replaced by the path of the next pages and the placeholder token ``csrf-token``, and the position of the next page in
its button by ``page-2-token`` and so on. A later page of reviews (a stream of
JSON updates separated by ``&&&``, not HTML) keeps only the reviews it appends and the button to the page after it.
The reviewers are anonymized as on a product page. Of a page that builds its reviews from JSON (one with
``#arp-bootstrap``) and its later pages (JSON), only the fields the parser reads are kept, with the same placeholders.

Scripts, styles, comments and all attributes the parser does not read are dropped. Links keep their path without
the product name and only the query parameters the parser reads (``k``, ``i``, ``rh``, ``s``, ``page``, ``node``,
``seller``).

Afterwards every page is checked with ``privacy_scan.py`` and against the values of the cookie jars, so session
tokens cannot survive. Always check the pages yourself as well.

Usage:

    python scripts/extract_fixtures.py RAW:FIXTURE...

    python scripts/extract_fixtures.py raw/s_0.html:tests/fixtures/de/search.html
"""

import argparse
import json
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup, Tag
from fixture_clean import HTML_PARSER, clean
from fixture_reviews import (
    anonymize_reviewers,
    extract_data,
    extract_data_page,
    extract_reviews,
    extract_stream,
    is_data,
    is_stream,
)
from privacy_scan import CHECKS, report

from amazon_products.parse import selectors

#: The cookie jars of amazon-auth, whose values must not survive
COOKIE_JARS = "~/.config/amazonorders/cookies*.json"
#: The parts of the page the parser reads, in the order they are written
PARTS = [
    selectors.SEARCH_CATEGORIES.split()[0],
    selectors.SEARCH_SORTS.split()[0],
    selectors.FILTERS,
    "[data-component-type='s-result-info-bar']",
]
#: The parts of a product page the parser reads, in the order they are written. A part within one written before
#: is not found again, it moved with that one.
PRODUCT_PARTS = [
    "#wayfinding-breadcrumbs_feature_div",
    selectors.PRODUCT_TITLE,
    *selectors.PRODUCT_BYLINE,
    "#acrPopover",
    selectors.PRODUCT_RATING_COUNT,
    selectors.PRODUCT_BOUGHT_PAST_MONTH,
    "#acBadge_feature_div",
    selectors.PRODUCT_PRICE_BLOCK,
    "#corePrice_feature_div",
    "#corePrice_desktop",
    selectors.PRODUCT_DEAL,
    "#promoPriceBlockMessage_feature_div",
    selectors.PRODUCT_COUPON,
    selectors.PRODUCT_AVAILABILITY,
    selectors.PRODUCT_DELIVERY,
    selectors.PRODUCT_FASTEST_DELIVERY,
    selectors.PRODUCT_SELLER,
    selectors.PRODUCT_SHIPS_FROM,
    selectors.PRODUCT_SELLER_LINK,
    "#aod-ingress-link",
    "#olpLinkWidget_feature_div",
    selectors.PRODUCT_MAIN_IMAGE,
    "#altImages",
    "#feature-bullets",
    selectors.PRODUCT_DESCRIPTION,
    "#productOverview_feature_div",
    "#prodDetails",
    "#detailBullets_feature_div",
    "#histogramTable",
]
#: Parts of a product page of which there are several
PRODUCT_LISTS = [selectors.PRODUCT_VARIATIONS, selectors.PRODUCT_REVIEW]
#: The parts of a page of offers the parser reads, besides the offers
OFFERS_PARTS = [selectors.OFFERS_TITLE, selectors.OFFERS_TOTAL]
#: The parts of the profile of a seller the parser reads
SELLER_PARTS = [
    selectors.SELLER_NAME,
    selectors.SELLER_SUMMARY,
    *selectors.SELLER_RATINGS.values(),
    "#seller-feedback-summary-histogram",
    selectors.SELLER_PHONE,
    "#page-section-detail-seller-info",
    "#feedback-table",
]
#: The name of the customer in the byline of a rating of a seller, e.g. "By Jane on December 7, 2026." or
#: "Von Jane am 7. Dezember 2026."
FEEDBACK_AUTHOR_RE = re.compile(r"^(\s*(?:By|Von)\s+).+?(\s+(?:on|am)\s+)")
#: The contacts of a seller, which may be those of a person, and the placeholders they are replaced by
SELLER_CONTACTS = [
    (dict(CHECKS)["e-mail address"], "seller@example.com"),
    (dict(CHECKS)["phone number"], "+00 000000000"),
    (dict(CHECKS)["North American phone number"], "+00 000000000"),
]


def extract(html: str) -> str:
    raw = BeautifulSoup(html, HTML_PARSER)
    page = BeautifulSoup("<!DOCTYPE html><html><head><meta charset='utf-8'></head><body></body></html>", HTML_PARSER)
    body = page.body
    if body is None:
        raise ValueError("The new page has no body")
    if raw.select_one(selectors.REVIEWS_DATA) is not None:
        extract_data_page(raw, body)
        return page.decode(formatter="html5")
    if raw.select_one(selectors.REVIEWS_LIST) is not None and raw.select_one(selectors.PRODUCT_TITLE) is None:
        extract_reviews(raw, body)
        return page.decode(formatter="html5")
    if raw.select_one(selectors.PRODUCT_TITLE) is not None:
        extract_product(raw, body)
        return page.decode(formatter="html5")
    if raw.select_one(selectors.OFFERS_CONTAINER) is not None:
        extract_offers(raw, body)
        return page.decode(formatter="html5")
    if raw.select_one(selectors.SELLER_NAME) is not None:
        extract_seller(raw, body)
        return page.decode(formatter="html5")
    for selector in PARTS:
        if (part := raw.select_one(selector)) is not None:
            body.append(clean(part))
    slot = page.new_tag("div", attrs={"class": "s-main-slot"})
    for item in raw.select(selectors.SEARCH_RESULT):
        slot.append(clean(item))
    if (next_page := raw.select_one(selectors.SEARCH_NEXT_PAGE)) is not None:
        slot.append(clean(next_page))
    body.append(slot)
    return page.decode(formatter="html5")


def extract_page(text: str) -> str:
    if is_data(text):
        return extract_data(text)
    return extract_stream(text) if is_stream(text) else extract(text)


def extract_product(raw: BeautifulSoup, body: Tag) -> None:
    for selector in PRODUCT_PARTS:
        if (part := raw.select_one(selector)) is not None:
            body.append(clean(part))
    for selector in PRODUCT_LISTS:
        for part in raw.select(selector):
            body.append(clean(part))
    anonymize_reviewers(body)


def extract_offers(raw: BeautifulSoup, body: Tag) -> None:
    container = Tag(name="div", attrs={"id": selectors.OFFERS_CONTAINER.removeprefix("#")})
    for selector in OFFERS_PARTS:
        if (part := raw.select_one(selector)) is not None:
            container.append(clean(part))
    for offer in raw.select(selectors.OFFERS):
        container.append(clean(offer))
    body.append(container)


def extract_seller(raw: BeautifulSoup, body: Tag) -> None:
    for selector in SELLER_PARTS:
        if (part := raw.select_one(selector)) is not None:
            body.append(clean(part))
    for number, byline in enumerate(body.select(selectors.SELLER_FEEDBACK_AUTHOR), 1):
        text = byline.get_text(" ", strip=True)
        # A byline in an unknown format is replaced as a whole, so no name can survive
        anonymized, count = FEEDBACK_AUTHOR_RE.subn(rf"\g<1>Customer {number}\g<2>", text)
        byline.string = anonymized if count else f"Customer {number}"
    for text in body.find_all(string=True):
        replaced = str(text)
        for pattern, placeholder in SELLER_CONTACTS:
            replaced = pattern.sub(placeholder, replaced)
        if replaced != text:
            text.replace_with(replaced)


def cookie_values() -> set[str]:
    values: set[str] = set()
    jars = Path(COOKIE_JARS).expanduser()
    for path in sorted(jars.parent.glob(jars.name)):
        data = json.loads(path.read_text(encoding="utf-8"))
        entries = data.values() if isinstance(data, dict) else data
        entries = [entry.get("value") if isinstance(entry, dict) else entry for entry in entries]
        values.update(value for value in entries if isinstance(value, str) and len(value) >= 12)
    return values


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pages", nargs="+", metavar="RAW:FIXTURE", help="a raw page and the fixture to write")
    args = parser.parse_args()
    secrets = cookie_values()
    failed = False
    warnings = 0
    for pair in args.pages:
        raw, separator, fixture = pair.partition(":")
        if not separator:
            parser.error(f"{pair!r} is not RAW:FIXTURE")
        text = Path(raw).read_text(encoding="utf-8")
        html = extract_page(text)
        if leaked := [value for value in secrets if value in html]:
            print(f"FAIL {fixture}: {len(leaked)} values of the cookie jars survived, nothing written")
            failed = True
            continue
        Path(fixture).parent.mkdir(parents=True, exist_ok=True)
        Path(fixture).write_text(html, encoding="utf-8")
        print(f"wrote {fixture} ({len(html):,} bytes)")
        warnings += report(fixture, html)
    if warnings:
        print(f"{warnings} possible personal data found, check the lines starting with WARN.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
