"""Reduce a part of a page to what the parser reads: no scripts, personal badges or tracking values."""

import re
from urllib.parse import parse_qsl, urlencode, urlsplit

from bs4 import Comment, Tag

from amazon_products.parse import selectors

#: The parser of the pages and their parts
HTML_PARSER = "html.parser"

#: The accessibility attributes the parser reads
ARIA_ATTRIBUTES = {"role", "aria-label", "aria-current", "aria-hidden", "aria-valuenow"}
#: The data attributes the parser reads
DATA_ATTRIBUTES = {
    "data-asin",
    "data-component-type",
    "data-cy",
    "data-a-strike",
    "data-hook",
    "data-reftag",
    "data-reviews-state-param",
    "data-old-hires",
    "data-initiallyselected",
    "data-initiallyunavailable",
    "data-csa-c-delivery-price",
}
#: Attributes the parser reads, or that tell what an element is
KEEP_ATTRIBUTES = {"id", "class", "href", "src", "value", "type", "checked", "alt"} | ARIA_ATTRIBUTES | DATA_ATTRIBUTES
#: Hidden inputs the parser reads, kept with their value
KEEP_INPUTS = {selectors.OFFERS_TOTAL.removeprefix("#")}
#: Badges of products the customer bought
PERSONAL = ["[id$='-past-purchased']"]
#: Query parameters the parser reads, all others are tracking values
KEEP_PARAMETERS = {"k", "i", "rh", "s", "page", "node", "seller"}
#: The language and product name before /dp/ in a product link, e.g. "/-/en/Product-Name/dp/B0..."
LINK_TITLE_RE = re.compile(r"^/.*?/(?=dp/)")
#: The tracking part of a path
REF_RE = re.compile(r"/ref=[^/?]*")


def clean(part: Tag) -> Tag:
    remove_unread(part)
    for tag in [part, *part.find_all(True)]:
        clean_attributes(tag)
    return part


def remove_unread(part: Tag) -> None:
    """Remove personal badges, scripts and the like, hidden inputs and comments."""
    for selector in PERSONAL:
        for tag in part.select(selector):
            tag.decompose()
    for tag in part.find_all(["script", "style", "noscript", "svg", "iframe", "link", "meta", "form"]):
        tag.decompose()
    # The hidden fields of the add-to-cart buttons hold merchant and offer IDs
    for tag in part.find_all("input", attrs={"type": lambda t: t != "checkbox"}):
        if tag.get("id") not in KEEP_INPUTS:
            tag.decompose()
    for comment in part.find_all(string=lambda s: isinstance(s, Comment)):
        comment.extract()


def clean_attributes(tag: Tag) -> None:
    """Keep only the attributes the parser reads, and links without tracking values."""
    for name in [name for name in tag.attrs if name not in KEEP_ATTRIBUTES]:
        del tag[name]
    if tag.name != "img" and "src" in tag.attrs:
        del tag["src"]
    if tag.name != "option" and tag.get("id") not in KEEP_INPUTS and "value" in tag.attrs:
        del tag["value"]
    if isinstance(href := tag.get("href"), str):
        tag["href"] = clean_link(href)


def clean_link(href: str) -> str:
    url = urlsplit(href)
    path = REF_RE.sub("", LINK_TITLE_RE.sub("/", url.path))
    query = urlencode([(key, value) for key, value in parse_qsl(url.query) if key in KEEP_PARAMETERS])
    return f"{path}?{query}" if query else path
