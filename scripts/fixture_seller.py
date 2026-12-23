"""Reduce the raw profile of a seller to a test fixture without personal data, for ``extract_fixtures.py``."""

import re

from bs4 import BeautifulSoup, Tag
from fixture_clean import clean
from privacy_scan import CHECKS

from amazon_products.parse import selectors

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
