import json
import logging
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
import responses
from amazonauth.conf import AmazonAuthConfig
from click.testing import CliRunner, Result

from amazon_products import cli as cli_module
from amazon_products.cli import EXIT_PARTIAL, cli
from tests.conftest import (
    COM_BASE_URL,
    COM_OFFERS,
    COM_OFFERS_ASIN,
    DE_BASE_URL,
    DE_NATIVE_PRODUCT,
    DE_OFFERS,
    DE_PRODUCT,
    DE_PRODUCT_ASIN,
    DE_REVIEWS,
    DE_REVIEWS_AJAX_URL,
    DE_REVIEWS_FILTERED,
    DE_REVIEWS_URL,
    DE_SEARCH,
    DE_SEARCH_URL,
    DE_SELLER,
    DE_SELLER_ID,
    TEXT_HTML_UTF8,
    WAF_CHALLENGE_PAGE,
    html_response,
    request_urls,
    store_login_cookies,
)


@pytest.fixture(autouse=True)
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the config, the session and the pages of the commands below ``tmp_path``, signed in."""

    def make_config(data: dict[str, Any]) -> AmazonAuthConfig:
        conf = AmazonAuthConfig(
            config_path=str(tmp_path / "config.yml"),
            data={
                "domain": "amazon.de",
                "cookie_jar_path": str(tmp_path / "cookies.json"),
                "output_dir": str(tmp_path / "output"),
                **data,
            },
        )
        store_login_cookies(conf)
        return conf

    monkeypatch.setattr(cli_module, "AmazonAuthConfig", make_config)


@pytest.fixture
def debug_logging() -> Iterator[None]:
    """Remove the handlers ``--debug`` adds, so they do not log in other tests."""
    yield
    for name in ("amazon_products", "amazonauth"):
        logger = logging.getLogger(name)
        logger.setLevel(logging.NOTSET)
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)


def run(*args: str) -> Result:
    return CliRunner().invoke(cli, ["--delay", "0", *args])


def params(url: str) -> dict[str, list[str]]:
    return parse_qs(urlparse(url).query)


def test_help() -> None:
    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0
    for command in ("search", "filters", "product", "offers", "seller", "login", "logout", "check-session"):
        assert command in result.output
    result = CliRunner().invoke(cli, ["search", "--help"])
    assert "--min-rating" in result.output
    assert "--exclude-sponsored" in result.output


def test_search(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    result = run("search", "usb c kabel")
    assert result.exit_code == 0, result.output
    assert result.output.startswith("  1. B0GX5WF5B9  10.98 EUR  RRP: 12.99 EUR")
    assert "22 of over 20,000 results shown, from 1 page" in result.output


def test_search_json(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    result = run("search", "usb c kabel", "--json", "--max-results", "3", "--exclude-sponsored")
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert len(data["items"]) == 3
    assert not [item for item in data["items"] if item["sponsored"]]
    assert data["parse_errors"] == []


def test_search_options(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    result = run(
        "search",
        "usb c kabel",
        "--category",
        "computers",
        "--node",
        "430160031",
        "--min-price",
        "5.5",
        "--max-price",
        "20",
        "--seller",
        "A2PGPJL0BBLHLX",
        "--refine",
        "p_123:3271",
        "--sort",
        "price-asc",
    )
    assert result.exit_code == 0, result.output
    assert params(request_urls(mock)[0]) == {
        "k": ["usb c kabel"],
        "i": ["computers"],
        "rh": ["n:430160031,p_36:550-2000,p_6:A2PGPJL0BBLHLX,p_123:3271"],
        "s": ["price-asc-rank"],
    }


def test_search_named_filters(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    result = run(
        "search", "usb c kabel", "--prime", "--min-rating", "4", "--brand", "Anker", "--filter", "Brands = UGREEN"
    )
    assert result.exit_code == 0, result.output
    assert params(request_urls(mock)[1])["rh"] == ["p_85:20943776031,p_72:419117031,p_123:3271|48431"]


def test_search_partial(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    mock.get(DE_SEARCH_URL, body="<p>No results area</p>", content_type=TEXT_HTML_UTF8)
    result = run("search", "usb c kabel", "--pages", "2")
    assert result.exit_code == EXIT_PARTIAL
    assert "22 of over 20,000 results shown" in result.stdout
    assert "Error: The page has no search results area (page: " in result.stderr
    assert ", page saved to " in result.stderr
    assert result.stderr.endswith("The result is incomplete, see parse_errors.\n")


def test_search_partial_not_saved(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    mock.get(DE_SEARCH_URL, body="<p>error</p>", status=500, content_type=TEXT_HTML_UTF8)
    result = run("search", "usb c kabel", "--pages", "2")
    assert result.exit_code == EXIT_PARTIAL
    assert "page saved to" not in result.stderr


@pytest.mark.parametrize("value", ["Brands", "=Anker", "Brands= "])
def test_search_bad_filter(mock: responses.RequestsMock, value: str) -> None:
    result = run("search", "usb c kabel", "--filter", value)
    assert result.exit_code == 2
    assert "is not GROUP=LABEL, e.g. 'Brands=Anker'" in result.output
    assert not mock.calls


def test_filters(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    result = run("filters", "usb c kabel")
    assert result.exit_code == 0, result.output
    assert "Brands (p_123)\n  [ ] Anker" in result.output
    assert "Departments (--category)" in result.output


def test_filters_json(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    result = run("filters", "usb c kabel", "--json")
    assert result.exit_code == 0, result.output
    assert len(json.loads(result.output)["categories"]) == 52


def test_session_expired(mock: responses.RequestsMock) -> None:
    sign_in = f"{DE_BASE_URL}/ap/signin?openid.return_to=x"
    mock.get(DE_SEARCH_URL, status=302, headers={"Location": sign_in})
    mock.get(sign_in, body="<form name='signIn'></form>", content_type=TEXT_HTML_UTF8)
    result = run("--domain", "amazon.de", "search", "kabel")
    assert result.exit_code == 1
    assert "Sign in again with:\n  amazon-products --domain amazon.de logout\n" in result.output
    assert "  amazon-products --domain amazon.de login\n" in result.output


def test_bot_challenge(mock: responses.RequestsMock) -> None:
    mock.get(DE_SEARCH_URL, body=WAF_CHALLENGE_PAGE, status=202, content_type=TEXT_HTML_UTF8)
    result = run("search", "kabel")
    assert result.exit_code == 1
    assert "with its bot protection" in result.output
    assert "sign in with:\n  amazon-products login\nIf you are signed in already, wait a while" in result.output


def test_filter_error(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    result = run("search", "kabel", "--filter", "Color=Red")
    assert result.exit_code == 1
    assert "Error: The results page offers no filter for --filter Color=Red." in result.output


def test_amazon_auth_error() -> None:
    result = run("--domain", "amazon.xyz", "search", "kabel")
    assert result.exit_code == 1
    assert 'Error: The domain "amazon.xyz" isn\'t an Amazon site.' in result.output


@pytest.mark.usefixtures("debug_logging")
def test_debug(mock: responses.RequestsMock, tmp_path: Path) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    result = run("--debug", "--output-dir", str(tmp_path / "pages"), "search", "kabel")
    assert result.exit_code == 0, result.output
    assert logging.getLogger("amazon_products").level == logging.DEBUG
    assert list((tmp_path / "pages").iterdir())


def test_product(mock: responses.RequestsMock) -> None:
    html_response(mock, f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}", DE_PRODUCT)
    result = run("product", f"{DE_BASE_URL}/-/en/Anker-Cable/dp/{DE_PRODUCT_ASIN}/ref=sr_1_1")
    assert result.exit_code == 0, result.output
    assert result.output.startswith("Anker 240 W USB C to USB C Cable PD 3.1 [Pack of 2] 1.8 m\n")
    assert "Sold by AnkerDirect DE (A2PGPJL0BBLHLX) · ships from Amazon" in result.output


def test_product_json(mock: responses.RequestsMock) -> None:
    html_response(mock, f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}", DE_PRODUCT)
    result = run("product", DE_PRODUCT_ASIN, "--json")
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert (data["asin"], data["price"]) == (DE_PRODUCT_ASIN, {"amount": "12.99", "currency": "EUR"})
    assert data["rating_histogram"]["5"] == 90


def test_product_invalid() -> None:
    result = run("product", "no asin")
    assert result.exit_code == 1
    assert "'no asin' is no ASIN or product URL." in result.output


OFFERS_URL = re.compile(re.escape(f"{DE_BASE_URL}/gp/product/ajax/aodAjaxMain?") + r".*")


def test_offers(mock: responses.RequestsMock) -> None:
    html_response(mock, OFFERS_URL, DE_OFFERS)
    result = run("offers", DE_PRODUCT_ASIN)
    assert result.exit_code == 0, result.output
    assert f"{DE_PRODUCT_ASIN} · 3 of 3 offers\n" in result.output
    assert "Featured offer: 12.99 EUR  + 0 EUR shipping  (6.50 EUR/count)\n" in result.output
    assert "filters" not in params(request_urls(mock)[0])


def test_offers_filters_json(mock: responses.RequestsMock) -> None:
    html_response(mock, OFFERS_URL, DE_OFFERS)
    result = run(
        "offers", DE_PRODUCT_ASIN, "--condition", "new", "--condition", "like-new", "--prime", "--free-shipping",
        "--pages", "2", "--json",
    )  # fmt: skip
    assert result.exit_code == 0, result.output
    assert params(request_urls(mock)[0])["filters"] == [
        '{"all":true,"new":true,"usedLikeNew":true,"primeEligible":true,"freeShipping":true}'
    ]
    data = json.loads(result.output)
    assert data["filters"] == ["new", "usedLikeNew", "primeEligible", "freeShipping"]
    assert (data["total_offers"], len(data["offers"]), data["pages"]) == (3, 3, 1)


def test_offers_partial(mock: responses.RequestsMock) -> None:
    url = re.compile(re.escape(f"{COM_BASE_URL}/gp/product/ajax/aodAjaxMain?") + r".*")
    html_response(mock, url, COM_OFFERS)
    mock.get(url, body="<p>not found</p>", status=404, content_type=TEXT_HTML_UTF8)
    result = run("--domain", "amazon.com", "offers", COM_OFFERS_ASIN, "--pages", "2")
    assert result.exit_code == EXIT_PARTIAL, result.output
    assert f"{COM_OFFERS_ASIN} · 10 of 51 offers\n" in result.output
    assert "The result is incomplete, see parse_errors." in result.output


def test_seller(mock: responses.RequestsMock) -> None:
    html_response(mock, f"{DE_BASE_URL}/sp?seller={DE_SELLER_ID}", DE_SELLER)
    result = run("seller", DE_SELLER_ID)
    assert result.exit_code == 0, result.output
    assert result.output.startswith(f"AnkerDirect DE\n{DE_SELLER_ID} · {DE_BASE_URL}/sp?seller={DE_SELLER_ID}\n")
    assert "  Business Name: Anker Technology (UK) Ltd\n" in result.output


def test_seller_json(mock: responses.RequestsMock) -> None:
    html_response(mock, f"{DE_BASE_URL}/sp?seller={DE_SELLER_ID}", DE_SELLER)
    result = run("seller", f"{DE_BASE_URL}/sp?seller={DE_SELLER_ID}", "--json")
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert (data["id"], data["rating"], data["rating_histogram"]["5"]) == (DE_SELLER_ID, "4.9", 94)


def test_seller_invalid() -> None:
    result = run("seller", "nobody")
    assert result.exit_code == 1
    assert "'nobody' is no seller ID or URL." in result.output


def test_reviews(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_REVIEWS_URL, DE_REVIEWS)
    result = run("reviews", DE_PRODUCT_ASIN)
    assert result.exit_code == 0, result.output
    assert result.output.startswith("Anker 240 W USB C to USB C Cable")
    assert f"{DE_PRODUCT_ASIN} · 10 of 3,036 reviews\n" in result.output
    assert "4.8★ (8,886 ratings)  5★ 90%  4★ 7%  3★ 2%  2★ 0%  1★ 1%\n" in result.output
    assert "Robustes Kabel, lädt schnell" in result.output
    assert request_urls(mock) == [f"{DE_BASE_URL}/product-reviews/{DE_PRODUCT_ASIN}"]


def test_reviews_options_json(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_REVIEWS_URL, DE_REVIEWS_FILTERED)
    result = run(
        "reviews", DE_PRODUCT_ASIN, "--sort", "recent", "--stars", "critical", "--verified", "--media",
        "--current-format", "--search", "kabel", "--json",
    )  # fmt: skip
    assert result.exit_code == 0, result.output
    assert params(request_urls(mock)[0]) == {
        "sortBy": ["recent"],
        "reviewerType": ["avp_only_reviews"],
        "formatType": ["current_format"],
        "mediaType": ["media_reviews_only"],
        "filterByStar": ["critical"],
        "filterByKeyword": ["kabel"],
    }
    data = json.loads(result.output)
    assert data["filters"] == {
        "sort": "recent",
        "stars": "critical",
        "verified": True,
        "media": True,
        "current_format": True,
        "keywords": "kabel",
    }
    assert (data["review_count"], len(data["reviews"]), data["pages"]) == (256, 10, 1)


@pytest.mark.parametrize(("stars", "value"), [("5", "five_star"), ("1", "one_star"), ("positive", "positive")])
def test_reviews_stars(mock: responses.RequestsMock, stars: str, value: str) -> None:
    html_response(mock, DE_REVIEWS_URL, DE_REVIEWS)
    result = run("reviews", DE_PRODUCT_ASIN, "--stars", stars)
    assert result.exit_code == 0, result.output
    assert params(request_urls(mock)[0]) == {"filterByStar": [value]}
    assert f"filters: {value}" in result.output


def test_reviews_partial(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_REVIEWS_URL, DE_REVIEWS)
    mock.post(DE_REVIEWS_AJAX_URL, body="<p>not found</p>", status=404, content_type=TEXT_HTML_UTF8)
    result = run("reviews", DE_PRODUCT_ASIN, "--pages", "2")
    assert result.exit_code == EXIT_PARTIAL, result.output
    assert "The result is incomplete, see parse_errors." in result.output


def test_language_native(mock: responses.RequestsMock) -> None:
    html_response(mock, f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}", DE_NATIVE_PRODUCT)
    result = run("--language", "native", "product", DE_PRODUCT_ASIN, "--json")
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["title"] == "Anker 240W USB C auf USB C kabel PD 3.1 [2 Stück 1,8m]"
    assert (data["price"], data["availability"]) == ({"amount": "12.99", "currency": "EUR"}, "Auf Lager")
    headers = mock.calls[0].request.headers
    assert headers["Accept-Language"] == "de-DE,de;q=0.9"
    assert "lc-acbde=de_DE" in headers["Cookie"]


def test_language_english(mock: responses.RequestsMock) -> None:
    html_response(mock, f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}", DE_PRODUCT)
    result = run("--language", "english", "product", DE_PRODUCT_ASIN)
    assert result.exit_code == 0, result.output
    assert "lc-acbde=en_GB" in mock.calls[0].request.headers["Cookie"]


def test_language_native_unsupported() -> None:
    result = run("--domain", "amazon.fr", "--language", "native", "product", DE_PRODUCT_ASIN)
    assert result.exit_code == 1
    assert "Error: The own language of amazon.fr is not supported, only English is." in result.output


def test_language_native_keeps_check_session_english(monkeypatch: pytest.MonkeyPatch) -> None:
    """The commands of amazon-auth read its English pages, whatever the language."""
    sessions: list[Any] = []

    def check_session(self: Any, verify: bool = False) -> bool:
        sessions.append(self)
        return True

    monkeypatch.setattr(cli_module.AmazonSession, "check_session", check_session)
    result = run("--language", "native", "check-session")
    assert result.exit_code == 0, result.output
    assert [session.config.constants.REQUEST_COOKIES for session in sessions] == [{"lc-acbde": "en_GB"}]
