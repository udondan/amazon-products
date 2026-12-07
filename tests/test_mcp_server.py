import json
import os
import re
import runpy
import threading
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import responses
from amazonauth.conf import AmazonAuthConfig
from amazonauth.exception import AmazonAuthBrowserNotInstalledError, AmazonAuthError
from click.testing import CliRunner
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult, ElicitRequestParams, ElicitResult, InputRequiredResult, TextContent

from amazon_products import mcp_server, mcp_sign_in, pages
from amazon_products.cli import cli
from amazon_products.mcp_server import Settings, create_server
from amazon_products.mcp_sign_in import StderrIO, browser_available
from amazon_products.models import Language
from tests.conftest import (
    COM_BASE_URL,
    COM_OFFERS,
    COM_OFFERS_ASIN,
    DE_BASE_URL,
    DE_NATIVE_PRODUCT,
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

pytestmark = pytest.mark.anyio

#: The CLI commands, without those that are no tools: logout changes nothing a tool needs, and mcp starts the server.
TOOLS = {"search", "filters", "product", "offers", "seller", "reviews", "check_session", "login"}
OFFERS_URL = re.compile(re.escape(f"{COM_BASE_URL}/gp/product/ajax/aodAjaxMain?") + r".*")


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the config and the session of the tools below ``tmp_path``, signed in, without any credentials."""

    def make_config(data: dict[str, Any]) -> AmazonAuthConfig:
        conf = AmazonAuthConfig(
            config_path=str(tmp_path / "config.yml"),
            data={"cookie_jar_path": str(tmp_path / "cookies.json"), "output_dir": str(tmp_path / "output"), **data},
        )
        if not (tmp_path / "signed-out").exists():
            store_login_cookies(conf)
        return conf

    monkeypatch.setattr(mcp_server, "AmazonAuthConfig", make_config)
    for name in ("AMAZON_USERNAME", "AMAZON_PASSWORD", "AMAZON_OTP_SECRET_KEY"):
        monkeypatch.delenv(name, raising=False)


def settings(domain: str = "amazon.de", language: Language = Language.ENGLISH) -> Settings:
    return Settings(config_data={"domain": domain}, delay=0, language=language)


async def call(name: str, server_settings: Settings | None = None, **arguments: Any) -> CallToolResult:
    async with Client(create_server(server_settings or settings())) as client:
        return await client.call_tool(name, arguments)


def text_of(result: CallToolResult) -> str:
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


async def ok(name: str, server_settings: Settings | None = None, **arguments: Any) -> str:
    result = await call(name, server_settings, **arguments)
    assert not result.is_error, text_of(result)
    return text_of(result)


async def error(name: str, server_settings: Settings | None = None, **arguments: Any) -> str:
    result = await call(name, server_settings, **arguments)
    assert result.is_error
    return text_of(result)


async def test_tools() -> None:
    async with Client(create_server(settings())) as client:
        tools = (await client.list_tools()).tools
    assert {tool.name for tool in tools} == TOOLS
    for tool in tools:
        assert tool.title
        assert tool.description
        assert tool.annotations is not None
        assert tool.annotations.read_only_hint is (tool.name != "login")
        assert tool.annotations.destructive_hint is False
        for name, schema in tool.input_schema["properties"].items():
            assert schema.get("description"), f"{tool.name}.{name}"


def test_tools_cover_the_cli() -> None:
    commands = {name.replace("-", "_") for name in cli.commands}
    assert commands - {"logout", "mcp"} == TOOLS


async def test_search(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    data = json.loads(await ok("search", keywords="usb c kabel", max_results=3))
    assert len(data["items"]) == 3
    assert data["parse_errors"] == []


async def test_search_options(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    await ok(
        "search",
        keywords="usb c kabel",
        prime=True,
        min_rating=4,
        brands=["Anker"],
        min_price=5,
        sort="price-asc",
        exclude_sponsored=True,
    )
    params = request_urls(mock)[-1]
    assert "s=price-asc-rank" in params
    assert "p_85%3A20943776031" in params


async def test_search_text(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    text = await ok("search", keywords="usb c kabel", response_format="text")
    assert "22 of over 20,000 results shown" in text


async def test_search_partial(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    mock.get(DE_SEARCH_URL, body="<p>No results area</p>", content_type=TEXT_HTML_UTF8)
    text = await ok("search", keywords="usb c kabel", pages=2, response_format="text")
    assert "Error: The page has no search results area (page: " in text
    assert text.endswith("The result is incomplete, see parse_errors.")


async def test_search_partial_json(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    mock.get(DE_SEARCH_URL, body="<p>No results area</p>", content_type=TEXT_HTML_UTF8)
    data = json.loads(await ok("search", keywords="usb c kabel", pages=2))
    assert len(data["parse_errors"]) == 1


@pytest.mark.parametrize("value", ["Brands", "=Anker"])
async def test_search_bad_filter(mock: responses.RequestsMock, value: str) -> None:
    text = await error("search", keywords="usb c kabel", filters=[value])
    assert "is not GROUP=LABEL, e.g. 'Brands=Anker'" in text
    assert not mock.calls


async def test_search_unknown_filter(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    text = await error("search", keywords="kabel", filters=["Color=Red"])
    assert "The results page offers no filter for --filter Color=Red." in text


async def test_search_invalid_argument(mock: responses.RequestsMock) -> None:
    await error("search", keywords="kabel", min_rating=5)
    assert not mock.calls


async def test_session_expired(mock: responses.RequestsMock) -> None:
    sign_in = f"{DE_BASE_URL}/ap/signin?openid.return_to=x"
    mock.get(DE_SEARCH_URL, status=302, headers={"Location": sign_in})
    mock.get(sign_in, body="<form name='signIn'></form>", content_type=TEXT_HTML_UTF8)
    text = await error("search", keywords="kabel")
    assert "Sign in again with:\n  amazon-products --domain amazon.de logout\n" in text


async def test_bot_challenge(mock: responses.RequestsMock) -> None:
    mock.get(DE_SEARCH_URL, body=WAF_CHALLENGE_PAGE, status=202, content_type=TEXT_HTML_UTF8)
    text = await error("search", keywords="kabel")
    assert "with its bot protection" in text
    assert "amazon-products --domain amazon.de login" in text


async def test_filters(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    html_response(mock, DE_SEARCH_URL, DE_SEARCH)
    assert len(json.loads(await ok("filters", keywords="usb c kabel"))["categories"]) == 52
    text = await ok("filters", keywords="usb c kabel", response_format="text")
    assert "Brands (p_123)\n  [ ] Anker" in text


async def test_product(mock: responses.RequestsMock) -> None:
    html_response(mock, f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}", DE_PRODUCT)
    html_response(mock, f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}", DE_PRODUCT)
    assert json.loads(await ok("product", asin_or_url=DE_PRODUCT_ASIN))["asin"] == DE_PRODUCT_ASIN
    assert DE_PRODUCT_ASIN in await ok("product", asin_or_url=DE_PRODUCT_ASIN, response_format="text")


async def test_delay_between_calls(mock: responses.RequestsMock, monkeypatch: pytest.MonkeyPatch) -> None:
    """The delay holds from the last request of a call to the first of the next one."""
    slept: list[float] = []
    monkeypatch.setattr(pages.time, "sleep", slept.append)
    html_response(mock, f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}", DE_PRODUCT)
    html_response(mock, f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}", DE_PRODUCT)
    server_settings = Settings(config_data={"domain": "amazon.de"}, delay=60)
    async with Client(create_server(server_settings)) as client:
        for _ in range(2):
            result = await client.call_tool("product", {"asin_or_url": DE_PRODUCT_ASIN})
            assert not result.is_error
    (wait,) = slept
    assert 50 < wait <= 90


async def test_product_native(mock: responses.RequestsMock) -> None:
    html_response(mock, f"{DE_BASE_URL}/dp/{DE_PRODUCT_ASIN}", DE_NATIVE_PRODUCT)
    data = json.loads(await ok("product", settings(language=Language.NATIVE), asin_or_url=DE_PRODUCT_ASIN))
    assert data["availability"] == "Auf Lager"
    assert "lc-acbde=de_DE" in mock.calls[0].request.headers["Cookie"]


async def test_product_invalid(mock: responses.RequestsMock) -> None:
    assert "B0" not in await error("product", asin_or_url="https://example.com/x")
    assert not mock.calls


async def test_offers(mock: responses.RequestsMock) -> None:
    html_response(mock, OFFERS_URL, COM_OFFERS)
    data = json.loads(
        await ok("offers", settings("amazon.com"), asin_or_url=COM_OFFERS_ASIN, conditions=["new"], free_shipping=True)
    )
    assert data["filters"] == ["new", "freeShipping"]


async def test_offers_partial_text(mock: responses.RequestsMock) -> None:
    html_response(mock, OFFERS_URL, COM_OFFERS)
    mock.get(OFFERS_URL, body="<p>not found</p>", status=404, content_type=TEXT_HTML_UTF8)
    text = await ok(
        "offers", settings("amazon.com"), asin_or_url=COM_OFFERS_ASIN, prime=True, pages=2, response_format="text"
    )
    assert f"{COM_OFFERS_ASIN} · 10 of 51 offers" in text
    assert text.endswith("The result is incomplete, see parse_errors.")


async def test_seller(mock: responses.RequestsMock) -> None:
    html_response(mock, f"{DE_BASE_URL}/sp?seller={DE_SELLER_ID}", DE_SELLER)
    html_response(mock, f"{DE_BASE_URL}/sp?seller={DE_SELLER_ID}", DE_SELLER)
    assert json.loads(await ok("seller", id_or_url=DE_SELLER_ID))["id"] == DE_SELLER_ID
    assert "AnkerDirect" in await ok("seller", id_or_url=DE_SELLER_ID, response_format="text")


async def test_reviews(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_REVIEWS_URL, DE_REVIEWS)
    text = await ok("reviews", asin_or_url=DE_PRODUCT_ASIN, response_format="text")
    assert "3,036" in text


async def test_reviews_filters(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_REVIEWS_URL, DE_REVIEWS_FILTERED)
    data = json.loads(
        await ok(
            "reviews",
            asin_or_url=DE_PRODUCT_ASIN,
            sort="recent",
            stars="critical",
            verified=True,
            media=True,
            current_format=True,
            search="kabel",
        )
    )
    assert len(data["reviews"]) == 10
    url = request_urls(mock)[0]
    for param in ("sortBy=recent", "filterByStar=critical", "reviewerType=avp_only_reviews", "filterByKeyword=kabel"):
        assert param in url


async def test_reviews_partial(mock: responses.RequestsMock) -> None:
    html_response(mock, DE_REVIEWS_URL, DE_REVIEWS)
    mock.post(DE_REVIEWS_AJAX_URL, body="<p>not found</p>", status=404, content_type=TEXT_HTML_UTF8)
    data = json.loads(await ok("reviews", asin_or_url=DE_PRODUCT_ASIN, pages=2))
    assert len(data["parse_errors"]) == 1


@pytest.mark.parametrize(
    ("verify", "valid", "stored", "expected", "text"),
    [
        (False, True, True, {"session_exists": True, "accepted": None}, "A session of amazon.de is saved."),
        (True, True, True, {"session_exists": True, "accepted": True}, "saved, and Amazon accepts it."),
        (True, False, True, {"session_exists": True, "accepted": False}, "no longer accepts it."),
        (False, False, False, {"session_exists": False, "accepted": None}, "No session of amazon.de is saved."),
    ],
)
async def test_check_session(
    monkeypatch: pytest.MonkeyPatch, verify: bool, valid: bool, stored: bool, expected: dict[str, Any], text: str
) -> None:
    sessions: list[Any] = []

    def check_session(self: Any, verify: bool = False) -> bool:
        sessions.append(self)
        return valid

    monkeypatch.setattr(mcp_server.AmazonSession, "check_session", check_session)
    monkeypatch.setattr(mcp_server.AmazonSession, "auth_cookies_stored", lambda self: stored)
    native = settings(language=Language.NATIVE)
    assert json.loads(await ok("check_session", native, verify=verify)) == {"site": "amazon.de", **expected}
    assert text in await ok("check_session", native, verify=verify, response_format="text")
    assert sessions[0].config.constants.REQUEST_COOKIES == {"lc-acbde": "en_GB"}


async def test_check_session_error() -> None:
    text = await error("check_session", settings("amazon.xyz"))
    assert 'The domain "amazon.xyz" isn\'t an Amazon site.' in text


def test_stderr_io(capsys: pytest.CaptureFixture[str]) -> None:
    io = StderrIO("amazon.de")
    io.echo("Hello")
    assert capsys.readouterr() == ("", "Hello\n")
    with pytest.raises(AmazonAuthError, match="Call login, or sign in in a terminal with: amazon-products --domain"):
        io.prompt("Enter the code")


@pytest.mark.parametrize(
    ("spec", "platform", "env", "expected"),
    [
        (None, "darwin", {}, False),
        (object(), "darwin", {}, True),
        (object(), "win32", {}, True),
        (object(), "linux", {}, False),
        (object(), "linux", {"DISPLAY": ":0"}, True),
        (object(), "linux", {"WAYLAND_DISPLAY": "wayland-0"}, True),
    ],
)
def test_browser_available(
    monkeypatch: pytest.MonkeyPatch, spec: object, platform: str, env: dict[str, str], expected: bool
) -> None:
    monkeypatch.setattr(mcp_sign_in.importlib.util, "find_spec", lambda name: spec)
    monkeypatch.setattr(mcp_sign_in.sys, "platform", platform)
    for name in ("DISPLAY", "WAYLAND_DISPLAY"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    assert browser_available() is expected


class SignIn:
    """Records what the sign-in did instead of sending requests, and asks the given questions."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, browser: bool) -> None:
        self.calls: list[str] = []
        self.answers: list[Any] = []
        self.browser_error: Exception | None = None
        self.form_error: Exception | None = None
        self.questions: list[tuple[str, dict[str, Any]]] = []
        recorder = self

        class BrowserLogin:
            def __init__(self, session: Any) -> None:
                self.session = session

            def login(self, timeout: int) -> None:
                recorder.calls.append(f"browser {timeout}")
                if recorder.browser_error:
                    raise recorder.browser_error

        def login(session: Any) -> None:
            recorder.calls.append("form")
            for msg, kwargs in recorder.questions:
                recorder.answers.append(session.io.prompt(msg, **kwargs))
            if recorder.form_error:
                raise recorder.form_error

        monkeypatch.setattr(mcp_sign_in, "browser_available", lambda: browser)
        monkeypatch.setattr(mcp_sign_in, "PlaywrightBrowserLogin", BrowserLogin)
        monkeypatch.setattr(mcp_server.AmazonSession, "login", login)
        monkeypatch.setattr(mcp_server.AmazonSession, "logout", lambda session: self.calls.append("logout"))


def credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AMAZON_USERNAME", "user@example.com")
    monkeypatch.setenv("AMAZON_PASSWORD", "secret")


#: The protocols of a connection: before MCP 2026-07-28 the server asks during the call, since then in its result.
MODES = ["legacy", "auto"]


async def sign_in(
    mode: str = "auto", answers: list[ElicitResult] | None = None, **arguments: Any
) -> tuple[CallToolResult, list[ElicitRequestParams]]:
    """Call login with a client that answers the questions with ``answers``, or one that cannot be asked."""
    questions: list[ElicitRequestParams] = []
    remaining = list(answers or [])

    async def elicit(context: Any, params: ElicitRequestParams) -> ElicitResult:
        questions.append(params)
        return remaining.pop(0)

    client = Client(create_server(settings()), mode=mode, elicitation_callback=elicit if answers else None)  # type: ignore[arg-type]
    async with client:
        result = await client.call_tool("login", arguments)
    return result, questions


async def test_login_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    recorded = SignIn(monkeypatch, browser=True)
    result, _ = await sign_in(timeout=60)
    assert text_of(result) == "Signed in to amazon.de, the session is saved."
    assert recorded.calls == ["logout", "browser 60"]


async def test_login_browser_signed_out(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "signed-out").touch()
    recorded = SignIn(monkeypatch, browser=True)
    result, _ = await sign_in()
    assert not result.is_error
    assert recorded.calls == ["browser 300"]


async def test_login_browser_not_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    recorded = SignIn(monkeypatch, browser=True)
    recorded.browser_error = AmazonAuthBrowserNotInstalledError("No browser is installed.")
    result, _ = await sign_in()
    assert result.is_error
    assert "No browser is installed. Install it with 'playwright install chromium'" in text_of(result)
    assert "amazon-products --domain amazon.de login" in text_of(result)


async def test_login_browser_not_installed_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    credentials(monkeypatch)
    recorded = SignIn(monkeypatch, browser=True)
    recorded.browser_error = AmazonAuthBrowserNotInstalledError("No browser is installed.")
    result, _ = await sign_in()
    assert not result.is_error
    assert recorded.calls == ["logout", "browser 300", "logout", "form"]


async def test_login_browser_error(monkeypatch: pytest.MonkeyPatch) -> None:
    recorded = SignIn(monkeypatch, browser=True)
    recorded.browser_error = AmazonAuthError("The sign-in timed out.")
    result, _ = await sign_in()
    assert result.is_error
    assert text_of(result).endswith("The sign-in timed out.")


async def test_login_crash(monkeypatch: pytest.MonkeyPatch) -> None:
    credentials(monkeypatch)
    recorded = SignIn(monkeypatch, browser=False)
    recorded.form_error = RuntimeError("boom")
    result, _ = await sign_in()
    assert result.is_error


async def test_login_no_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    recorded = SignIn(monkeypatch, browser=False)
    result, _ = await sign_in()
    assert result.is_error
    assert "no username and password are set (AMAZON_USERNAME, AMAZON_PASSWORD)" in text_of(result)
    assert recorded.calls == []


@pytest.mark.parametrize("mode", MODES)
async def test_login_form(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    credentials(monkeypatch)
    recorded = SignIn(monkeypatch, browser=False)
    recorded.questions = [("Enter the one-time passcode", {})]
    result, questions = await sign_in(mode, [ElicitResult(action="accept", content={"answer": "123456"})])
    assert text_of(result) == "Signed in to amazon.de, the session is saved."
    assert recorded.calls == ["logout", "form"]
    assert recorded.answers == ["123456"]
    (question,) = questions
    assert question.message == "Enter the one-time passcode"
    assert question.requested_schema["properties"]["answer"]["type"] == "string"


@pytest.mark.parametrize("mode", MODES)
async def test_login_form_choice(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    credentials(monkeypatch)
    recorded = SignIn(monkeypatch, browser=False)
    recorded.questions = [
        ("Where should the one-time password be sent?", {"type": int, "choices": ["0: SMS", "1: Voice"]}),
        ("Enter the characters", {"img_url": "https://example.com/captcha.jpg"}),
    ]
    answers = [
        ElicitResult(action="accept", content={"answer": 1}),
        ElicitResult(action="accept", content={"answer": "x"}),
    ]
    result, questions = await sign_in(mode, answers)
    assert not result.is_error, text_of(result)
    first, second = questions
    assert first.message == "Where should the one-time password be sent?\n0: SMS\n1: Voice"
    assert first.requested_schema["properties"]["answer"]["type"] == "integer"
    assert second.message == "Enter the characters\nImage: https://example.com/captcha.jpg"
    assert recorded.answers == [1, "x"]


@pytest.mark.parametrize("mode", MODES)
async def test_login_form_declined(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    credentials(monkeypatch)
    recorded = SignIn(monkeypatch, browser=False)
    recorded.questions = [("Enter the one-time passcode", {})]
    result, _ = await sign_in(mode, [ElicitResult(action="decline")])
    assert result.is_error
    assert text_of(result).endswith("The sign-in was stopped: the user did not answer (decline).")


@pytest.mark.parametrize("mode", MODES)
async def test_login_form_without_elicitation(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    credentials(monkeypatch)
    recorded = SignIn(monkeypatch, browser=False)
    recorded.questions = [("Enter the one-time passcode", {})]
    result, _ = await sign_in(mode)
    assert result.is_error
    assert 'Amazon asked "Enter the one-time passcode", and this client cannot ask the user.' in text_of(result)


async def login_rounds(*responses: dict[str, Any] | None) -> list[Any]:
    """Drive the rounds of login by hand on a connection of MCP 2026-07-28: each retry sends the request state of
    the first round and the given input responses."""

    async def elicit(context: Any, params: ElicitRequestParams) -> ElicitResult:
        raise AssertionError("not asked during the call")  # pragma: no cover

    results: list[Any] = []
    async with Client(create_server(settings()), elicitation_callback=elicit) as client:
        first = await client.session.call_tool("login", {}, allow_input_required=True)
        results.append(first)
        assert isinstance(first, InputRequiredResult)
        for response in responses:
            results.append(
                await client.session.call_tool(
                    "login", {}, input_responses=response, request_state=first.request_state, allow_input_required=True
                )
            )
    return results


async def test_login_answer_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    credentials(monkeypatch)
    SignIn(monkeypatch, browser=False).questions = [("Enter the one-time passcode", {})]
    _, result = await login_rounds(None)
    assert result.is_error
    assert text_of(result).endswith("The sign-in was stopped: the user did not answer (no answer).")


async def test_login_answer_wrong_form(monkeypatch: pytest.MonkeyPatch) -> None:
    credentials(monkeypatch)
    SignIn(monkeypatch, browser=False).questions = [("Choose", {"type": int})]
    _, result = await login_rounds({"answer": ElicitResult(action="accept", content={"answer": "SMS"})})
    assert text_of(result).endswith("The sign-in was stopped: the answer has the wrong form.")


async def test_login_answered_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    credentials(monkeypatch)
    SignIn(monkeypatch, browser=False).questions = [("Enter the one-time passcode", {})]
    answer = {"answer": ElicitResult(action="accept", content={"answer": "123456"})}
    _, done, again = await login_rounds(answer, answer)
    assert text_of(done) == "Signed in to amazon.de, the session is saved."
    assert again.is_error
    assert text_of(again).endswith("The sign-in is over, or was stopped. Call login again.")


async def test_login_called_again(monkeypatch: pytest.MonkeyPatch) -> None:
    """A new call of login stops the sign-in that waits for an answer."""
    credentials(monkeypatch)
    recorded = SignIn(monkeypatch, browser=False)
    recorded.questions = [("Enter the one-time passcode", {})]
    tools = mcp_server._Tools(settings())
    first = mcp_sign_in.SignIn(lambda started: started.ask(mcp_sign_in.Question("Code?", number=False)), timeout=5)
    tools.sign_ins.waiting["old"] = first
    assert isinstance(first.next(), mcp_sign_in.Question)
    tools.sign_ins._stop_all()
    error = first.next()
    assert isinstance(error, AmazonAuthError)
    assert str(error) == "The sign-in was stopped: login was called again."
    assert tools.sign_ins.waiting == {}


async def test_login_while_running() -> None:
    """A new call of login fails while a sign-in still runs, e.g. in a browser window."""
    tools = mcp_server._Tools(settings())
    release = threading.Event()
    running = mcp_sign_in.SignIn(lambda started: str(release.wait(5)), timeout=7)
    tools.sign_ins.active = running
    with pytest.raises(ToolError) as raised:
        await tools.sign_ins.login(SimpleNamespace(request_state=None), 30)  # type: ignore[arg-type]
    release.set()
    assert str(raised.value) == (
        "A sign-in is already running: finish it in the browser window or answer its question, or call login "
        "again after 7 seconds, when it is stopped."
    )
    assert running.next() == "True"
    assert tools.sign_ins.active is running


def test_sign_in_timeout() -> None:
    sign_in = mcp_sign_in.SignIn(
        lambda started: started.ask(mcp_sign_in.Question("Code?", number=False)), timeout=0.01
    )
    assert isinstance(sign_in.next(), mcp_sign_in.Question)
    error = sign_in.next()
    assert isinstance(error, AmazonAuthError)
    assert str(error) == "The sign-in was stopped: no answer came in time."
    sign_in._thread.join()
    assert not sign_in.running


def test_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    started: list[Settings] = []
    monkeypatch.setattr(mcp_server, "run", started.append)
    monkeypatch.setenv("AMAZON_PRODUCTS_LANGUAGE", "native")
    monkeypatch.setenv("AMAZON_PRODUCTS_DELAY", "3")
    result = CliRunner().invoke(cli, ["--domain", "amazon.de", "mcp"])
    assert result.exit_code == 0, result.output
    (started_settings,) = started
    assert started_settings.language is Language.NATIVE
    assert started_settings.delay == 3
    assert started_settings.domain == "amazon.de"


def test_run(monkeypatch: pytest.MonkeyPatch) -> None:
    ran: list[Any] = []
    monkeypatch.setattr(mcp_server.MCPServer, "run", lambda server: ran.append(server))
    monkeypatch.setenv("AMAZON_USERNAME", "<UNKNOWN>")
    monkeypatch.setenv("AMAZON_PASSWORD", "secret")
    mcp_server.run(settings())
    assert len(ran) == 1
    assert "AMAZON_USERNAME" not in os.environ
    assert os.environ["AMAZON_PASSWORD"] == "secret"


def test_settings_without_domain() -> None:
    assert Settings().domain is None


def test_main(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr("sys.argv", ["amazon-products", "--help"])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module("amazon_products", run_name="__main__")
    assert exit_info.value.code == 0
    assert " mcp " in capsys.readouterr().out


def test_version() -> None:
    result = CliRunner().invoke(cli, ["--version"])
    assert result.exit_code == 0
    assert result.output == f"amazon-products, version {version('amazon-products')}\n"


async def test_server_version() -> None:
    async with Client(create_server(settings())) as client:
        assert client.server_info.version == version("amazon-products")
