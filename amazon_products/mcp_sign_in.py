"""The sign-in of the MCP server's ``login`` tool, and the I/O of amazon-auth over stdio.

``login`` signs in in a browser window if Playwright (the ``browser`` extra) and a display are there. Otherwise it
signs in with the username and password of amazon-auth's config or environment, in a thread of its own, and asks the
user each question of amazon-auth (the one-time password, the device to send it to, a captcha) through the client.
"""

import importlib.util
import os
import queue
import secrets
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import anyio.to_thread
from amazonauth.contrib.browser.playwright import PlaywrightBrowserLogin
from amazonauth.exception import AmazonAuthBrowserNotInstalledError, AmazonAuthError
from amazonauth.session import AmazonSession, IODefault
from mcp.server.elicitation import render_elicitation_schema
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ElicitRequest, ElicitRequestFormParams, ElicitResult, InputRequiredResult
from pydantic import BaseModel, Field, create_model

from amazon_products.exceptions import ProductsError
from amazon_products.options import command, error_message

#: The seconds the user has to sign in in the browser window, or to answer a question, by default.
SIGN_IN_TIMEOUT = 300
#: The key of the answer to a question of the sign-in.
ANSWER = "answer"
#: The first version of MCP in which a server asks for input in the result of a call, not with requests.
INPUT_REQUIRED_VERSION = "2026-07-28"


class StderrIO(IODefault):
    """The I/O of amazon-auth over stdio: messages go to stderr, and a question fails, as nobody can answer it."""

    def __init__(self, domain: str | None) -> None:
        self.domain = domain

    def echo(self, msg: str, **kwargs: Any) -> None:
        print(msg, file=sys.stderr)

    def prompt(self, msg: str, type: Any | None = None, **kwargs: Any) -> Any:
        raise AmazonAuthError(
            f'Amazon asked "{msg}", which only the login tool can ask the user. Call login, or sign in in a '
            f"terminal with: {command(self.domain, 'login')}"
        )


@dataclass(frozen=True)
class Question:
    """A question amazon-auth asks during the sign-in: a one-time password, the device to send it to or a captcha."""

    message: str
    number: bool

    def schema(self) -> type[BaseModel]:
        """The form of the answer."""
        description = "The number of the choice." if self.number else "The answer."
        answer_type: type[Any] = int if self.number else str
        return create_model("Answer", answer=(answer_type, Field(description=description)))


class SignIn:
    """A sign-in in a thread of its own, which waits for the answer to each question of amazon-auth.

    The ``login`` tool reads its :meth:`next` event, asks the user each question and passes the answer on with
    :meth:`answer`. Between two calls of the tool the thread waits for an answer, ``timeout`` seconds at most.
    """

    def __init__(self, run: Callable[["SignIn"], str], timeout: float) -> None:
        self.timeout = timeout
        self.question: Question | None = None
        self._events: queue.Queue[Question | str | Exception] = queue.Queue()
        self._answers: queue.Queue[Any] = queue.Queue()
        self._thread = threading.Thread(target=self._run, args=(run,), name="amazon-sign-in", daemon=True)
        self._thread.start()

    def _run(self, run: Callable[["SignIn"], str]) -> None:
        try:
            self._events.put(run(self))
        except Exception as e:
            self._events.put(e)

    def ask(self, question: Question) -> Any:
        """Ask a question, in the thread of the sign-in, and wait for the answer."""
        self.question = question
        self._events.put(question)
        try:
            answer = self._answers.get(timeout=self.timeout)
        except queue.Empty:
            raise AmazonAuthError("The sign-in was stopped: no answer came in time.") from None
        if isinstance(answer, Exception):
            raise answer
        return answer

    def next(self) -> Question | str | Exception:
        """The next event of the sign-in: a question, the message of its success, or its error."""
        return self._events.get()

    def answer(self, answer: Any) -> None:
        """Answer the question, or stop the sign-in with an error."""
        self._answers.put(answer)

    @property
    def running(self) -> bool:
        """Whether the thread of the sign-in still runs."""
        return self._thread.is_alive()


class SignInIO(StderrIO):
    """The I/O of amazon-auth for the ``login`` tool: a question goes to the user through the client."""

    def __init__(self, domain: str | None, sign_in: SignIn) -> None:
        super().__init__(domain)
        self.sign_in = sign_in

    def prompt(self, msg: str, type: Any | None = None, **kwargs: Any) -> Any:
        lines = [msg, *(str(choice) for choice in kwargs.get("choices") or [])]
        if kwargs.get("img_url"):
            lines.append(f"Image: {kwargs['img_url']}")
        return self.sign_in.ask(Question("\n".join(lines), number=type is int))


def browser_available() -> bool:
    """Whether a browser window can be opened to sign in: Playwright is installed, and there is a display."""
    if importlib.util.find_spec("playwright") is None:
        return False
    return sys.platform in ("darwin", "win32") or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


class SignIns:
    """The sign-ins of the ``login`` tool of one server.

    ``session`` gives a session of the server's site, with the given I/O, whose pages are in English, as amazon-auth
    reads them.
    """

    def __init__(self, domain: str | None, session: Callable[[IODefault], AmazonSession]) -> None:
        self.domain = domain
        self.session = session
        #: The sign-ins that wait for an answer, by the request state of the call that asked.
        self.waiting: dict[str, SignIn] = {}
        #: The last sign-in that was started, which may still run.
        self.active: SignIn | None = None

    async def login(self, ctx: Context, timeout: int) -> str | InputRequiredResult:
        """Run the sign-in, and ask the user each question of amazon-auth through the client.

        On a connection of MCP 2026-07-28 or later the server may not send requests of its own, so the call
        returns the question, and the client calls again with the answer: the sign-in waits for it in its thread.
        Before that, the question is sent to the client during the call.
        """
        sign_in = self._sign_in_of(ctx, timeout)
        while True:
            event = await anyio.to_thread.run_sync(sign_in.next)
            if not isinstance(event, Question):
                return self._result(event)
            asked = await self._ask(ctx, sign_in, event)
            if asked is not None:
                return asked

    def _sign_in_of(self, ctx: Context, timeout: int) -> SignIn:
        """The sign-in the call answers a question of, with the answer passed on, or a new one."""
        if not ctx.request_state:
            return self._start(timeout)
        sign_in = self.waiting.pop(ctx.request_state, None)
        if sign_in is None:
            raise ToolError("The sign-in is over, or was stopped. Call login again.")
        sign_in.answer(_answer_of((ctx.input_responses or {}).get(ANSWER), sign_in.question))
        return sign_in

    def _start(self, timeout: int) -> SignIn:
        """Start a sign-in. One that waits for the answer to a question in a later call is stopped, one that still
        runs (a browser window is open, or a question is asked during a call) fails the call, so only one runs."""
        active = self.active
        if active is not None and active.running and active not in self.waiting.values():
            raise ToolError(
                "A sign-in is already running: finish it in the browser window or answer its question, or call "
                f"login again after {active.timeout} seconds, when it is stopped."
            )
        self._stop_all()
        self.active = SignIn(lambda sign_in: self._run(sign_in, timeout), timeout=timeout)
        return self.active

    def _result(self, event: str | Exception) -> str:
        """The message of a sign-in that ended, or its error."""
        if isinstance(event, (ProductsError, AmazonAuthError)):
            raise ToolError(error_message(event, self.domain)) from event
        if isinstance(event, Exception):
            raise event
        return event

    async def _ask(self, ctx: Context, sign_in: SignIn, question: Question) -> InputRequiredResult | None:
        """Ask the user a question of the sign-in: during the call, or in its result, which ends the call."""
        capabilities = ctx.client_capabilities
        if capabilities is None or capabilities.elicitation is None:
            sign_in.answer(
                AmazonAuthError(
                    f'Amazon asked "{question.message}", and this client cannot ask the user. Sign in in a '
                    f"terminal with: {command(self.domain, 'login')}"
                )
            )
            return None
        schema = question.schema()
        if _input_required(ctx):
            key = secrets.token_urlsafe(16)
            self.waiting[key] = sign_in
            params = ElicitRequestFormParams(
                message=question.message, requested_schema=render_elicitation_schema(schema)
            )
            return InputRequiredResult(input_requests={ANSWER: ElicitRequest(params=params)}, request_state=key)
        result = await ctx.elicit(question.message, schema)
        answer = getattr(result.data, "answer") if result.action == "accept" else _stopped(result.action)  # noqa: B009
        sign_in.answer(answer)
        return None

    def _stop_all(self) -> None:
        """Stop the sign-ins that wait for an answer that never came, so only one sign-in runs."""
        for sign_in in self.waiting.values():
            sign_in.answer(AmazonAuthError("The sign-in was stopped: login was called again."))
        self.waiting.clear()

    def _run(self, sign_in: SignIn, timeout: int) -> str:
        """Sign in in a browser window if one can be opened, otherwise with the username, password and questions."""
        if not (browser_available() and self._browser_login(timeout)):
            self._form_login(sign_in)
        return f"Signed in to {self.session(StderrIO(self.domain)).config.site}, the session is saved."

    def _browser_login(self, timeout: int) -> bool:
        """Sign in in a browser window. False if the browser is not installed, but a username and password are."""
        session = self.session(StderrIO(self.domain))
        _logout_first(session)
        try:
            PlaywrightBrowserLogin(session).login(timeout=timeout)
        except AmazonAuthBrowserNotInstalledError as e:
            if session.username and session.password:
                return False
            raise AmazonAuthError(
                f"{e} Install it with 'playwright install chromium', or sign in in a terminal with: "
                f"{command(self.domain, 'login')}"
            ) from e
        return True

    def _form_login(self, sign_in: SignIn) -> None:
        """Sign in with the username and password, and ask the user each question of amazon-auth."""
        session = self.session(SignInIO(self.domain, sign_in))
        if not (session.username and session.password):
            raise AmazonAuthError(
                "No browser window can be opened here (that needs the browser extra, amazon-products[browser], and "
                "a display), and no username and password are set (AMAZON_USERNAME, AMAZON_PASSWORD). Set them for "
                f"the server, or sign in in a terminal with: {command(self.domain, 'login')}"
            )
        _logout_first(session)
        session.login()


def _logout_first(session: AmazonSession) -> None:
    """Sign out of a saved session, so the sign-in starts fresh, as the login command of the CLI does."""
    if session.auth_cookies_stored():
        session.logout()


def _input_required(ctx: Context) -> bool:
    """Whether the connection asks for input in the result of a call (MCP 2026-07-28 and later)."""
    protocol = ctx.protocol_version
    return protocol is not None and protocol >= INPUT_REQUIRED_VERSION


def _stopped(action: str) -> AmazonAuthError:
    """The error that stops a sign-in whose question the user did not answer."""
    return AmazonAuthError(f"The sign-in was stopped: the user did not answer ({action}).")


def _answer_of(response: Any, question: Question | None) -> Any:
    """The answer of the user to a question, from the response the client sent with its call, or the error."""
    if not isinstance(response, ElicitResult) or question is None:
        return _stopped("no answer")
    if response.action != "accept":
        return _stopped(response.action)
    try:
        return getattr(question.schema().model_validate(response.content or {}), "answer")  # noqa: B009
    except ValueError:
        return AmazonAuthError("The sign-in was stopped: the answer has the wrong form.")
