"""Request Amazon's pages with a :class:`~amazonauth.session.AmazonSession`, signed in or not.

Every URL is checked against :data:`READ_ONLY_URLS` before it is requested, and every request is a ``GET``, so
nothing on the account can be changed, even if a page changes.
"""

import logging
import os
import random
import re
import time
from collections.abc import Callable
from datetime import datetime
from typing import TypeVar
from urllib.parse import urljoin, urlparse

from amazonauth.exception import AmazonAuthError
from amazonauth.session import AmazonSession
from bs4 import BeautifulSoup
from requests import Response

from amazon_products.exceptions import (
    BotChallengeError,
    CaptchaError,
    NotFoundError,
    PageStructureError,
    ProductsError,
    SessionExpiredError,
)
from amazon_products.models import ParseError

logger = logging.getLogger(__name__)

T = TypeVar("T")

#: The only URLs (path and query) that are requested. Everything else is refused with a
#: :class:`~amazon_products.exceptions.ProductsError` before it is sent.
READ_ONLY_URLS = [
    # Search results page
    re.compile(r"/s\?(?=(?:[^#]*&)?k=)[^#]*"),
    # Product page, also with a language prefix and the title before it, e.g. /-/en/Anker-Cable/dp/B0DXDTX47W
    re.compile(r"(?:/[^/?#]+){0,3}/dp/[A-Z0-9]{10}(?:/[^?#]*)?(?:\?[^#]*)?"),
    # All offers of a product
    re.compile(r"/gp/product/ajax/aodAjaxMain\?(?=(?:[^#]*&)?asin=[A-Z0-9]{10}(?:&|$))[^#]*"),
    # Profile of a seller
    re.compile(r"/sp\?(?=(?:[^#]*&)?seller=[A-Z0-9]+(?:&|$))[^#]*"),
]

#: Status of the page Amazon blocks robots with, e.g. "Sorry! Something went wrong!" or "Tut uns Leid!".
BLOCKED_STATUS = 503
#: The most redirects followed for one page.
MAX_REDIRECTS = 5
#: The AWS WAF challenge, a page that only loads the requested one after its JavaScript has run.
WAF_CHALLENGE = re.compile(r"\bwindow\.gokuProps\s*=|<script[^>]+\.awswaf\.com/[^>]*challenge\.js")


def default_failed_dir() -> str:
    """``amazon-products/failed`` in the user's cache directory, where pages that could not be read are saved."""
    cache_dir = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    return os.path.join(cache_dir, "amazon-products", "failed")


class PageLoader:
    """Load the read-only pages of the session's Amazon site, retry those that fail and save them for analysis.

    :param session: A session of amazon-auth, signed in or not.
    :param delay: Seconds to wait between two requests, as a person would. Up to half of it is added at random.
    :param retry_delay: Seconds to wait before loading a page a second time that could not be loaded or read.
    :param failed_dir: The directory where pages that could not be read are saved, defaults to
        :func:`default_failed_dir`.
    """

    def __init__(
        self, session: AmazonSession, delay: float, retry_delay: float, failed_dir: str | None = None
    ) -> None:
        self.session = session
        self.delay = delay
        self.retry_delay = retry_delay
        self.failed_dir = failed_dir or default_failed_dir()
        self.base_url: str = session.config.constants.BASE_URL.rstrip("/")
        #: When the last request was sent, to keep :attr:`delay` to the next one.
        self._last_request: float | None = None

    def load_page(
        self, url: str, name: str, parse: Callable[[BeautifulSoup, str], T]
    ) -> tuple[T | None, list[ParseError]]:
        """Load and parse a page, and a second time after :attr:`retry_delay` if that fails.

        An attempt fails if the page cannot be loaded or the parser raises. Every received page of a failed attempt
        is saved to :attr:`failed_dir`.

        :returns: The result of the first successful attempt and no errors. If both fail, ``None`` and the errors of
            the second attempt.
        :raises SessionExpiredError: If Amazon asks to sign in.
        :raises CaptchaError: If Amazon answers with a captcha or its bot protection. It is not retried.
        :raises NotFoundError: If the page does not exist. It is not retried.
        """
        result, errors = self._attempt(url, f"{name}_1", parse)
        if not errors:
            return result, []
        logger.info(f"Loading {url} again in {self.retry_delay} s: {errors[0].message}")
        time.sleep(self.retry_delay)
        return self._attempt(url, f"{name}_2", parse)

    def _attempt(
        self, url: str, name: str, parse: Callable[[BeautifulSoup, str], T]
    ) -> tuple[T | None, list[ParseError]]:
        """Load and parse a page once, see :meth:`load_page`. The page is saved if it fails."""
        html = None
        try:
            html = self.get(url)
            return parse(self.soup(html), url), []
        except (CaptchaError, SessionExpiredError, NotFoundError):
            raise
        except (ProductsError, AmazonAuthError) as e:
            message = e.message if isinstance(e, PageStructureError) else str(e)
            html_path = self._write_failed_file(name, html) if html is not None else None
            return None, [
                ParseError(url=url, message=message, selector=getattr(e, "selector", None), html_path=html_path)
            ]

    def _write_failed_file(self, name: str, text: str) -> str | None:
        """Save a page that could not be read, also without ``debug``, so its structure can be analyzed."""
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = os.path.join(self.failed_dir, f"{timestamp}_{name}.html")
        try:
            os.makedirs(self.failed_dir, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        except OSError as e:
            logger.warning(f"The page that could not be read was not saved to {path}: {e}")
            return None
        logger.debug(f"Page that could not be read written to file: {path}")
        return path

    def get(self, url: str) -> str:
        """Request a page with ``GET``, after :attr:`delay` since the last request.

        Redirects are followed only to read-only URLs, and never to the sign-in page.

        :raises ProductsError: If the URL or a redirect is not a known read-only URL of the site, or the page cannot
            be loaded.
        :raises SessionExpiredError: If Amazon redirects to the sign-in page.
        """
        self._check_read_only(url)
        self._wait()
        try:
            response = self._follow(url)
        finally:
            self._last_request = time.monotonic()
        return self._text(response, url)

    def _follow(self, url: str) -> Response:
        """Request ``url`` and follow its redirects, each only if it is a read-only URL too.

        :raises SessionExpiredError: If Amazon redirects to the sign-in page, which is not requested.
        """
        # A page of the site that links the requested one, as when following a link in a browser
        headers = {"Referer": f"{self.base_url}/", "Sec-Fetch-Site": "same-origin"}
        location = url
        for _ in range(MAX_REDIRECTS + 1):
            response = self.session.get(location, headers=headers, allow_redirects=False).response
            if not response.is_redirect:
                return response
            location = urljoin(location, response.headers["Location"])
            if self._is_sign_in(location):
                raise SessionExpiredError(f"Amazon redirected {url} to the sign-in page.")
            self._check_read_only(location)
        raise ProductsError(f"Amazon redirected {url} more than {MAX_REDIRECTS} times.")

    def _is_sign_in(self, url: str) -> bool:
        sign_in_url: str = self.session.config.constants.SIGN_IN_URL
        return url.startswith(sign_in_url) or urlparse(url).path.startswith(urlparse(sign_in_url).path)

    def _wait(self) -> None:
        if self._last_request is None or self.delay <= 0:
            return
        # A jitter, so the requests are not evenly spaced. Not used for security.
        delay = self.delay * (1 + random.random() / 2)  # nosec B311
        remaining = delay - (time.monotonic() - self._last_request)
        if remaining > 0:
            time.sleep(remaining)

    def _check_read_only(self, url: str) -> None:
        parsed = urlparse(url)
        path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
        if (
            f"{parsed.scheme}://{parsed.netloc}" != self.base_url
            or parsed.fragment
            or not any(pattern.fullmatch(path) for pattern in READ_ONLY_URLS)
        ):
            raise ProductsError(f"Refused to request {url!r}, it is not a known read-only URL.")

    def _text(self, response: Response, url: str) -> str:
        if response.status_code == 404:
            raise NotFoundError(f"The page {url} does not exist.")
        # Amazon sends some pages without charset, where requests would fall back to ISO-8859-1.
        charset = response.encoding if "charset" in response.headers.get("Content-Type", "").lower() else None
        text = response.content.decode(charset or "utf-8", errors="replace")
        if WAF_CHALLENGE.search(text) or response.status_code == BLOCKED_STATUS:
            raise BotChallengeError(f"Amazon answered {url} with its bot protection instead of the page.")
        if not response.ok:
            raise ProductsError(self.session.build_response_error(response))
        return text

    def soup(self, html: str) -> BeautifulSoup:
        return BeautifulSoup(html, self.session.config.bs4_parser)
