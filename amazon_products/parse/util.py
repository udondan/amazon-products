import re
from collections.abc import Iterable

from bs4 import BeautifulSoup, Tag
from bs4.element import NavigableString

from amazon_products.exceptions import CaptchaError, SessionExpiredError
from amazon_products.locales.base import normalize_space
from amazon_products.parse import selectors

#: An image, e.g. ``…/images/I/71uvfb9TpWL._AC_SL1500_.jpg``. Groups: id, type.
IMAGE = re.compile(r"/images/I/(?P<id>[^./]+)\.(?:[^/]*\.)?(?P<type>jpe?g|png|gif|webp)$")
#: The URL of an image in full size.
IMAGE_URL = "https://m.media-amazon.com/images/I/{id}.{type}"
#: Classes of elements that are not shown: popovers that open on a click, and hidden elements.
HIDDEN_CLASSES = {"a-popover-preload", "aok-hidden", "a-hidden"}


def text_of(tag: Tag | None, separator: str = " ") -> str | None:
    """The normalized text of a tag, or ``None`` if the tag is missing or empty."""
    if tag is None:
        return None
    return normalize_space(tag.get_text(separator)) or None


def spoken_text_of(tag: Tag | None, without_links: bool = False) -> str | None:
    """The normalized text of a tag as a screen reader reads it: without the parts hidden from it.

    Amazon shows a price twice, e.g. ``€12.99 € 12 . 99``: once for screen readers (``a-offscreen``) and once on
    screen, hidden from them (``aria-hidden``). Popovers and hidden elements are left out as well.

    :param without_links: Leave out the text of links too, e.g. ``Terms`` after a promotion.
    """
    if tag is None:
        return None
    # The exact type leaves out comments, scripts and styles, which are subclasses
    texts = (
        text
        for text in tag.find_all(string=True)
        if type(text) is NavigableString and not _hidden_within(text, tag, without_links)
    )
    return normalize_space(" ".join(texts)) or None


def _hidden_within(text: NavigableString, tag: Tag, without_links: bool) -> bool:
    """Whether ``text`` or one of its parents up to ``tag`` is hidden from screen readers, or a link to leave out."""
    for parent in text.parents:
        if parent.get("aria-hidden") == "true" or HIDDEN_CLASSES.intersection(parent.get("class") or []):
            return True
        if without_links and parent.name == "a":
            return True
        if parent is tag:
            break
    return False


def attr_of(tag: Tag | None, name: str) -> str | None:
    value = tag.get(name) if tag is not None else None
    if isinstance(value, list):
        value = " ".join(value)
    return value or None


def check_page(soup: BeautifulSoup, page: str | None = None) -> None:
    """Raise if the page is a captcha or sign-in page instead of the requested one."""
    if any(soup.select_one(selector) for selector in selectors.CAPTCHA):
        raise CaptchaError(
            "Amazon answered with a captcha. Open Amazon in a browser, solve it there and try again later."
            + (f" (page: {page})" if page else "")
        )
    if any(soup.select_one(selector) for selector in selectors.SIGN_IN):
        raise SessionExpiredError("Amazon asks to sign in" + (f" (page: {page})" if page else "") + ".")


def full_size_images(sources: Iterable[str | None]) -> list[str]:
    """The URLs of the images in full size, of their URLs in any size, each once and in their order."""
    images = (IMAGE.search(source) for source in sources if source)
    urls = (IMAGE_URL.format(id=image.group("id"), type=image.group("type")) for image in images if image)
    return list(dict.fromkeys(urls))
