import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import responses
from amazonauth.conf import AmazonAuthConfig
from amazonauth.session import AmazonSession
from bs4 import BeautifulSoup

from amazon_products.constants import NATIVE_LANGUAGE_CONSTANTS
from amazon_products.locales import get_locale
from amazon_products.locales.base import ProductsLocale
from amazon_products.models import Language

FIXTURES = Path(__file__).parent / "fixtures"
HTML_PARSER = "html.parser"
TEXT_HTML_UTF8 = "text/html;charset=UTF-8"

DE_DOMAIN = "amazon.de"
DE_BASE_URL = "https://www.amazon.de"
COM_BASE_URL = "https://www.amazon.com"
ES_DOMAIN = "amazon.es"
ES_BASE_URL = "https://www.amazon.es"
#: The first results page of "usb c kabel" on amazon.de, 22 results of "over 20,000", with a next page.
DE_SEARCH = "de/search.html"
#: The second results page of "usb c kabel" on amazon.de.
DE_SEARCH_PAGE_2 = "de/search-page-2.html"
#: "usb c kabel" in the department computers, filtered by 4 stars & up and the brand Anker: 27 of 82 results.
DE_SEARCH_FILTERED = "de/search-filtered.html"
#: The first results page of "usb c cable" on amazon.com, anonymous from Germany, so the prices are in EUR.
COM_SEARCH = "com/search.html"
#: An Anker cable on amazon.de, sold by AnkerDirect DE, shipped by Amazon, with a promotion, variations and reviews.
DE_PRODUCT = "de/product.html"
DE_PRODUCT_ASIN = "B0DXDTX47W"
#: An Amazon Basics cable on amazon.de, sold and shipped by Amazon, with a "10% off" promotion.
DE_PRODUCT_AMAZON = "de/product-amazon.html"
#: A cable on amazon.de with a coupon.
DE_PRODUCT_COUPON = "de/product-coupon.html"
#: A cable on amazon.de with a limited time deal: list price, savings and three variation rows.
DE_PRODUCT_DEAL = "de/product-deal.html"
#: An Anker cable on amazon.com, anonymous from Germany: EUR prices, the product overview table and two deliveries.
COM_PRODUCT = "com/product.html"
#: A cable on amazon.com that cannot be shipped to Germany: no price and no offer.
COM_PRODUCT_UNAVAILABLE = "com/product-unavailable.html"
#: The offers of :data:`DE_PRODUCT`: the featured one of AnkerDirect DE and three others, with Prime.
DE_OFFERS = "de/offers.html"
#: The profile of AnkerDirect DE on amazon.de, with its legal information and five ratings.
DE_SELLER = "de/seller.html"
DE_SELLER_ID = "A2PGPJL0BBLHLX"
#: The first page of the offers of a book on amazon.com, anonymous from Germany: the featured one and 10 of 51.
COM_OFFERS = "com/offers.html"
COM_OFFERS_ASIN = "0735211299"
#: The second page of :data:`COM_OFFERS`: 10 offers, an empty featured offer and no total.
COM_OFFERS_PAGE_2 = "com/offers-page-2.html"
#: :data:`COM_OFFERS` filtered by the condition "Used - Like New": the featured offer and all 8.
COM_OFFERS_FILTERED = "com/offers-filtered.html"
#: The offers of :data:`COM_PRODUCT_UNAVAILABLE`: none, and no featured offer.
COM_OFFERS_NONE = "com/offers-none.html"
#: The profile of AnkerDirect on amazon.com, with a rating that Amazon struck out.
COM_SELLER = "com/seller.html"
COM_SELLER_ID = "A294P4X9EWVXLJ"
#: The first page of the reviews of :data:`DE_PRODUCT`, signed in: 10 of 3,036, two with pictures, and a button to
#: the next page.
DE_REVIEWS = "de/reviews.html"
#: :data:`DE_REVIEWS` sorted by date and filtered by critical reviews of verified purchases: 10 of 256.
DE_REVIEWS_FILTERED = "de/reviews-filtered.html"
#: :data:`DE_REVIEWS` filtered by words that no review contains.
DE_REVIEWS_NONE = "de/reviews-none.html"
#: The second page of :data:`DE_REVIEWS`, as its button loads it: a stream of updates with 10 reviews.
DE_REVIEWS_PAGE_2 = "de/reviews-page-2.txt"
#: The first page of the reviews of a PNY SSD on amazon.es, signed in, which builds them from JSON: 10 of 506, and the
#: path of the next page.
ES_REVIEWS = "es/reviews.html"
ES_REVIEWS_ASIN = "B08M49JGKB"
#: :data:`ES_REVIEWS` sorted by date and filtered by critical reviews: 10 of 78, one with pictures.
ES_REVIEWS_FILTERED = "es/reviews-filtered.html"
#: The second page of :data:`ES_REVIEWS`: JSON with 10 reviews.
ES_REVIEWS_PAGE_2 = "es/reviews-page-2.json"
ES_REVIEWS_URL = re.compile(re.escape(ES_BASE_URL) + r"/product-reviews/.*")
ES_REVIEWS_DATA_URL = re.compile(re.escape(ES_BASE_URL) + r"/portal/customer-reviews/ajax/reviews/get/\?.*")
DE_REVIEWS_URL = re.compile(re.escape(DE_BASE_URL) + r"/product-reviews/.*")
DE_REVIEWS_AJAX_URL = re.compile(re.escape(DE_BASE_URL) + r"/portal/customer-reviews/ajax/reviews/get/.*")
#: The values of the filters of :data:`DE_SEARCH`.
DE_PRIME = "p_85:20943776031"
DE_FOUR_STARS = "p_72:419117031"
DE_ANKER = "p_123:3271"
#: The pages of amazon.de in German (``--language native``): the same searches, product, offers, seller and reviews
#: as the English ones above.
#: "usb c kabel": 22 results of "more than 20.000", with a next page.
DE_NATIVE_SEARCH = "de/native/search.html"
#: "usb c kabel" filtered by Prime, 4 stars & up and the brand Anker: 22 of 124 results.
DE_NATIVE_SEARCH_FILTERED = "de/native/search-filtered.html"
#: :data:`DE_PRODUCT` in German.
DE_NATIVE_PRODUCT = "de/native/product.html"
#: :data:`DE_OFFERS` in German: the featured offer and three others.
DE_NATIVE_OFFERS = "de/native/offers.html"
#: :data:`DE_SELLER` in German.
DE_NATIVE_SELLER = "de/native/seller.html"
#: :data:`DE_REVIEWS` in German: 10 of 3.036.
DE_NATIVE_REVIEWS = "de/native/reviews.html"
#: The second page of :data:`DE_NATIVE_REVIEWS`.
DE_NATIVE_REVIEWS_PAGE_2 = "de/native/reviews-page-2.txt"
#: Any search results page of amazon.de or amazon.com.
DE_SEARCH_URL = re.compile(re.escape(DE_BASE_URL) + r"/s\?.*")
COM_SEARCH_URL = re.compile(re.escape(COM_BASE_URL) + r"/s\?.*")


def read_fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def soup_of(name: str) -> BeautifulSoup:
    return BeautifulSoup(read_fixture(name), HTML_PARSER)


#: The AWS WAF challenge as Amazon sends it with status 202, reduced to what identifies it.
WAF_CHALLENGE_PAGE = """<!DOCTYPE html><html><head>
<script type="text/javascript">
window.gokuProps = {
"key":"TEST",
"iv":"TEST",
"context":"TEST"
};
</script>
<script src="https://0123456789ab.edge.sdk.awswaf.com/0123456789ab/0123456789ab/challenge.js"></script>
</head><body><div id="challenge-container"></div></body></html>"""
#: The page Amazon blocks robots with, sent with status 503.
BLOCKED_PAGE = "<!DOCTYPE html><html><body><h4>Sorry! Something went wrong!</h4></body></html>"
CAPTCHA_PAGE = """<html><body><form action="/errors/validateCaptcha">
<input id="captchacharacters" name="field-keywords"></form></body></html>"""


@pytest.fixture(scope="session")
def de() -> ProductsLocale:
    return get_locale(DE_DOMAIN)


@pytest.fixture(scope="session")
def de_native() -> ProductsLocale:
    """The locale of the pages of amazon.de in German."""
    return get_locale(DE_DOMAIN, Language.NATIVE)


@pytest.fixture(scope="session")
def com() -> ProductsLocale:
    return get_locale("amazon.com")


@pytest.fixture(scope="session")
def es() -> ProductsLocale:
    return get_locale(ES_DOMAIN)


@pytest.fixture(autouse=True)
def failed_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Save the pages that could not be read below ``tmp_path`` and send requests without waiting."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setattr("amazon_products.pages.time.sleep", lambda seconds: None)
    return tmp_path / "cache" / "amazon-products" / "failed"


@pytest.fixture
def mock() -> Iterator[responses.RequestsMock]:
    with responses.RequestsMock(assert_all_requests_are_fired=False) as mock:
        yield mock


def make_session(
    tmp_path: Path, domain: str = DE_DOMAIN, logged_in: bool = True, debug: bool = False, native: bool = False
) -> Any:
    """A session of amazon-auth that only uses files below ``tmp_path``, in the site's own language if ``native``."""
    data = {
        "domain": domain,
        "cookie_jar_path": str(tmp_path / "cookies.json"),
        "output_dir": str(tmp_path / "output"),
    }
    if native:
        data["constants_class"] = NATIVE_LANGUAGE_CONSTANTS
    config = AmazonAuthConfig(config_path=str(tmp_path / "config.yml"), data=data)
    if logged_in:
        store_login_cookies(config)
    return AmazonSession(config=config, debug=debug)


def store_login_cookies(config: Any) -> None:
    cookies = dict.fromkeys(config.constants.COOKIES_SET_WHEN_AUTHENTICATED, "test")
    Path(config.cookie_jar_path).parent.mkdir(parents=True, exist_ok=True)
    Path(config.cookie_jar_path).write_text(json.dumps(cookies), encoding="utf-8")


def html_response(mock: responses.RequestsMock, url: str | re.Pattern[str], name: str, status: int = 200) -> None:
    """Answer one request of ``url`` with a fixture."""
    mock.get(url, body=read_fixture(name).encode(), content_type=TEXT_HTML_UTF8, status=status)


def request_urls(mock: responses.RequestsMock) -> list[str]:
    return [call.request.url or "" for call in mock.calls]
