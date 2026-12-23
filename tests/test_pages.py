from pathlib import Path

import pytest
import responses
from bs4 import BeautifulSoup
from requests import ConnectionError as RequestsConnectionError

from amazon_products import pages
from amazon_products.exceptions import (
    BotChallengeError,
    CaptchaError,
    NotFoundError,
    PageStructureError,
    ProductsError,
    SessionExpiredError,
)
from amazon_products.pages import PageLoader, default_failed_dir
from tests.conftest import (
    BLOCKED_PAGE,
    CAPTCHA_PAGE,
    DE_BASE_URL,
    TEXT_HTML_UTF8,
    WAF_CHALLENGE_PAGE,
    make_session,
)

URL = f"{DE_BASE_URL}/s?k=kabel"


@pytest.fixture
def loader(tmp_path: Path) -> PageLoader:
    return PageLoader(make_session(tmp_path), delay=0, retry_delay=0)


def title(soup: BeautifulSoup, url: str) -> str:
    tag = soup.select_one("h1")
    if tag is None:
        raise PageStructureError("No title", url, "h1")
    return tag.get_text()


def test_default_failed_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert default_failed_dir() == str(tmp_path / "cache" / "amazon-products" / "failed")
    monkeypatch.delenv("XDG_CACHE_HOME")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    assert default_failed_dir() == str(tmp_path / "home" / ".cache" / "amazon-products" / "failed")


@pytest.mark.parametrize(
    "url",
    [
        f"{DE_BASE_URL}/s?k=kabel&page=2",
        f"{DE_BASE_URL}/s?i=computers&k=kabel",
        f"{DE_BASE_URL}/dp/B0DXDTX47W",
        f"{DE_BASE_URL}/-/en/Anker-Cable/dp/B0DXDTX47W/ref=sr_1_1?th=1",
        f"{DE_BASE_URL}/gp/product/ajax/aodAjaxMain?asin=B0DXDTX47W&pageno=1",
        f"{DE_BASE_URL}/gp/product/ajax/aodAjaxMain?pageno=2&asin=0735211299&filters=%7B%22all%22%3Atrue%7D",
        f"{DE_BASE_URL}/sp?seller=A2PGPJL0BBLHLX",
        f"{DE_BASE_URL}/sp?ie=UTF8&seller=A2PGPJL0BBLHLX&asin=B0DXDTX47W",
        f"{DE_BASE_URL}/portal/customer-reviews/ajax/reviews/get/?asin=B0DXDTX47W&pageNumber=2&nextPageToken=x",
        f"{DE_BASE_URL}/portal/customer-reviews/ajax/reviews/get/?pageNumber=2&asin=B0DXDTX47W",
    ],
)
def test_read_only_urls(loader: PageLoader, mock: responses.RequestsMock, url: str) -> None:
    mock.get(url, body="<h1>ok</h1>", content_type=TEXT_HTML_UTF8)
    assert loader.get(url) == "<h1>ok</h1>"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.amazon.com/s?k=kabel",
        "http://www.amazon.de/s?k=kabel",
        f"{DE_BASE_URL}/s?k=kabel#top",
        f"{DE_BASE_URL}/s?i=computers",
        f"{DE_BASE_URL}/s?kk=kabel",
        f"{DE_BASE_URL}/s",
        f"{DE_BASE_URL}/gp/cart/view.html?k=kabel",
        f"{DE_BASE_URL}/sx?k=kabel",
        f"{DE_BASE_URL}/dp/B0DXDTX47",
        f"{DE_BASE_URL}/a/b/c/d/dp/B0DXDTX47W",
        f"{DE_BASE_URL}/dp/B0DXDTX47W#reviews",
        f"{DE_BASE_URL}/gp/product/ajax/aodAjaxMain?pageno=1",
        f"{DE_BASE_URL}/gp/product/ajax/aodAjaxMain?asin=B0DXDTX47",
        f"{DE_BASE_URL}/gp/product/ajax/aodAjaxMain?xasin=B0DXDTX47W",
        f"{DE_BASE_URL}/gp/product/ajax/aodAjaxMain?asin=B0DXDTX47W#offers",
        f"{DE_BASE_URL}/sp?seller=",
        f"{DE_BASE_URL}/sp?sellers=A2PGPJL0BBLHLX",
        f"{DE_BASE_URL}/sp/x?seller=A2PGPJL0BBLHLX",
        f"{DE_BASE_URL}/gp/aag/main?seller=A2PGPJL0BBLHLX",
        f"{DE_BASE_URL}/portal/customer-reviews/ajax/reviews/get/",
        f"{DE_BASE_URL}/portal/customer-reviews/ajax/reviews/get/?pageNumber=2",
        f"{DE_BASE_URL}/portal/customer-reviews/ajax/reviews/get/?asin=B0DXDTX47",
        f"{DE_BASE_URL}/portal/customer-reviews/ajax/reviews/get/?asin=B0DXDTX47W#top",
        f"{DE_BASE_URL}/portal/customer-reviews/ajax/reviews/get/ref=x?asin=B0DXDTX47W",
        f"{DE_BASE_URL}/portal/customer-reviews/ajax/helpful-vote/submit?asin=B0DXDTX47W",
    ],
)
def test_refuses_other_urls(loader: PageLoader, mock: responses.RequestsMock, url: str) -> None:
    with pytest.raises(ProductsError, match="it is not a known read-only URL"):
        loader.get(url)
    assert not mock.calls


def test_headers_and_delay(tmp_path: Path, mock: responses.RequestsMock, monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr(pages.time, "sleep", sleeps.append)
    monkeypatch.setattr(pages.random, "random", lambda: 1.0)
    clock = iter([100.0, 100.5, 101.0, 110.0, 120.0])
    monkeypatch.setattr(pages.time, "monotonic", lambda: next(clock))
    loader = PageLoader(make_session(tmp_path), delay=2, retry_delay=0)
    mock.get(URL, body="<h1>ok</h1>", content_type=TEXT_HTML_UTF8)
    loader.get(URL)  # sent at 100.0
    loader.get(URL)  # 0.5 s later, waits the rest of 3 s
    loader.get(URL)  # 9 s later, does not wait
    assert sleeps == [2.5]
    headers = mock.calls[0].request.headers
    assert (headers["Referer"], headers["Sec-Fetch-Site"]) == (f"{DE_BASE_URL}/", "same-origin")


def test_decodes_without_charset(loader: PageLoader, mock: responses.RequestsMock) -> None:
    mock.get(URL, body="<h1>Größe</h1>".encode(), content_type="text/html")
    assert loader.get(URL) == "<h1>Größe</h1>"


@pytest.mark.parametrize(
    ("status", "body", "error", "message"),
    [
        (202, WAF_CHALLENGE_PAGE, BotChallengeError, "answered .* with its bot protection"),
        (200, WAF_CHALLENGE_PAGE, BotChallengeError, "with its bot protection"),
        (503, BLOCKED_PAGE, BotChallengeError, "with its bot protection"),
        (404, "<h1>Not found</h1>", NotFoundError, "does not exist"),
    ],
)
def test_not_the_page(
    loader: PageLoader,
    mock: responses.RequestsMock,
    failed_dir: Path,
    status: int,
    body: str,
    error: type[Exception],
    message: str,
) -> None:
    mock.get(URL, body=body, status=status, content_type=TEXT_HTML_UTF8)
    with pytest.raises(error, match=message):
        loader.load_page(URL, "search", title)
    # Neither retried nor saved
    assert len(mock.calls) == 1
    assert not failed_dir.exists()


def test_captcha_is_not_retried(loader: PageLoader, mock: responses.RequestsMock) -> None:
    mock.get(URL, body=CAPTCHA_PAGE, content_type=TEXT_HTML_UTF8)

    def parse(soup: BeautifulSoup, url: str) -> str:
        if soup.select_one("#captchacharacters"):
            raise CaptchaError("captcha")
        return ""

    with pytest.raises(CaptchaError):
        loader.load_page(URL, "search", parse)
    assert len(mock.calls) == 1


def test_sign_in_redirect(loader: PageLoader, mock: responses.RequestsMock) -> None:
    sign_in = f"{DE_BASE_URL}/ap/signin?openid.return_to=x"
    mock.get(URL, status=302, headers={"Location": sign_in})
    mock.get(sign_in, body="<form name='signIn'></form>", content_type=TEXT_HTML_UTF8)
    with pytest.raises(SessionExpiredError, match=r"redirected .* to the sign-in page"):
        loader.load_page(URL, "search", title)
    # The sign-in page is not requested
    assert [call.request.url for call in mock.calls] == [URL]


def test_follows_read_only_redirect(loader: PageLoader, mock: responses.RequestsMock) -> None:
    target = f"{DE_BASE_URL}/s?k=kabel&page=1"
    mock.get(URL, status=301, headers={"Location": "/s?k=kabel&page=1"})
    mock.get(target, body="<h1>ok</h1>", content_type=TEXT_HTML_UTF8)
    assert loader.get(URL) == "<h1>ok</h1>"
    assert [call.request.url for call in mock.calls] == [URL, target]


def test_refuses_other_redirect(loader: PageLoader, mock: responses.RequestsMock) -> None:
    mock.get(URL, status=302, headers={"Location": f"{DE_BASE_URL}/gp/cart/view.html"})
    with pytest.raises(ProductsError, match=r"Refused to request .*/gp/cart/view\.html"):
        loader.get(URL)
    assert len(mock.calls) == 1


def test_too_many_redirects(loader: PageLoader, mock: responses.RequestsMock) -> None:
    mock.get(URL, status=302, headers={"Location": URL})
    with pytest.raises(ProductsError, match="more than 5 times"):
        loader.get(URL)
    assert len(mock.calls) == pages.MAX_REDIRECTS + 1


def test_retry(loader: PageLoader, mock: responses.RequestsMock, failed_dir: Path) -> None:
    mock.get(URL, body="<p>broken</p>", content_type=TEXT_HTML_UTF8)
    mock.get(URL, body="<h1>ok</h1>", content_type=TEXT_HTML_UTF8)
    assert loader.load_page(URL, "search", title) == ("ok", [])
    assert len(mock.calls) == 2
    assert [path.name.endswith("_search_1.html") for path in failed_dir.iterdir()] == [True]


def test_fails_twice(loader: PageLoader, mock: responses.RequestsMock, failed_dir: Path) -> None:
    mock.get(URL, body="<p>broken</p>", content_type=TEXT_HTML_UTF8)
    result, errors = loader.load_page(URL, "search", title)
    assert result is None
    assert len(errors) == 1
    error = errors[0]
    assert (error.url, error.message, error.selector) == (URL, "No title", "h1")
    assert error.html_path is not None
    assert Path(error.html_path).parent == failed_dir
    assert Path(error.html_path).name.endswith("_search_2.html")
    assert Path(error.html_path).read_text(encoding="utf-8") == "<p>broken</p>"


def test_server_error_and_connection_error(loader: PageLoader, mock: responses.RequestsMock) -> None:
    mock.get(URL, body="<p>error</p>", status=500, content_type=TEXT_HTML_UTF8)
    mock.get(URL, body=RequestsConnectionError("connection refused"))
    result, errors = loader.load_page(URL, "search", title)
    assert result is None
    # The page of the second attempt was not received, so it is not saved
    assert errors[0].message.startswith(f"The page {URL} returned no response: connection refused.")
    assert errors[0].html_path is None


def test_server_error_message(loader: PageLoader, mock: responses.RequestsMock) -> None:
    mock.get(URL, body="<p>error</p>", status=500, content_type=TEXT_HTML_UTF8)
    result, errors = loader.load_page(URL, "search", title)
    assert result is None
    assert errors[0].message.startswith(f"The page {URL} returned 500.")
    assert errors[0].selector is None
    assert errors[0].html_path is None


def test_failed_page_not_saved(tmp_path: Path, mock: responses.RequestsMock, caplog: pytest.LogCaptureFixture) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("", encoding="utf-8")
    loader = PageLoader(make_session(tmp_path), delay=0, retry_delay=0, failed_dir=str(blocker / "failed"))
    mock.get(URL, body="<p>broken</p>", content_type=TEXT_HTML_UTF8)
    result, errors = loader.load_page(URL, "search", title)
    assert result is None
    assert errors[0].html_path is None
    assert "The page that could not be read was not saved" in caplog.text


FORM_URL = f"{DE_BASE_URL}/portal/customer-reviews/ajax/reviews/get/ref=cm_cr_arp_d_paging_btm_2"


def upper(text: str, url: str) -> str:
    if "broken" in text:
        raise PageStructureError("Broken", url)
    return text.upper()


def test_post(loader: PageLoader, mock: responses.RequestsMock) -> None:
    mock.post(FORM_URL, body="ok", content_type=TEXT_HTML_UTF8)
    assert loader.post(FORM_URL, {"asin": "B0DXDTX47W"}, {"Referer": URL}) == "ok"
    request = mock.calls[0].request
    assert (request.method, request.body) == ("POST", "asin=B0DXDTX47W")
    assert (request.headers["Referer"], request.headers["Origin"]) == (URL, DE_BASE_URL)
    assert request.headers["Content-Type"].startswith("application/x-www-form-urlencoded")


@pytest.mark.parametrize(
    "url",
    [
        f"{DE_BASE_URL}/s?k=kabel",
        f"{DE_BASE_URL}/gp/cart/view.html",
        f"{DE_BASE_URL}/portal/customer-reviews/ajax/reviews/get/ref=x?y=1",
        "https://www.amazon.com/portal/customer-reviews/ajax/reviews/get/",
    ],
)
def test_post_refuses_other_urls(loader: PageLoader, mock: responses.RequestsMock, url: str) -> None:
    with pytest.raises(ProductsError, match="Refused to request"):
        loader.post(url, {}, {})
    assert len(mock.calls) == 0


def test_get_refuses_form_urls(loader: PageLoader, mock: responses.RequestsMock) -> None:
    with pytest.raises(ProductsError, match="Refused to request"):
        loader.get(FORM_URL)


def test_post_sign_in_redirect(loader: PageLoader, mock: responses.RequestsMock) -> None:
    mock.post(FORM_URL, status=302, headers={"Location": "/ap/signin?openid.return_to=x"})
    with pytest.raises(SessionExpiredError, match="to the sign-in page"):
        loader.post(FORM_URL, {}, {})
    assert len(mock.calls) == 1


def test_post_other_redirect(loader: PageLoader, mock: responses.RequestsMock) -> None:
    mock.post(FORM_URL, status=302, headers={"Location": "/s?k=kabel"})
    with pytest.raises(ProductsError, match=r"to .*/s\?k=kabel, which is not followed"):
        loader.post(FORM_URL, {}, {})
    assert len(mock.calls) == 1


def test_load_form_retry(loader: PageLoader, mock: responses.RequestsMock, failed_dir: Path) -> None:
    mock.post(FORM_URL, body="broken", content_type=TEXT_HTML_UTF8)
    mock.post(FORM_URL, body="ok", content_type=TEXT_HTML_UTF8)
    assert loader.load_form(FORM_URL, {}, {}, "reviews_2", upper) == ("OK", [])
    assert len(mock.calls) == 2
    assert [path.name.endswith("_reviews_2_1.html") for path in failed_dir.iterdir()] == [True]
