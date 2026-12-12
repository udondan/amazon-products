"""The constants of amazon-auth for pages in the site's own language instead of English."""

from typing import Any

from amazonauth.constants import AuthConstants

from amazon_products.locales import native_language_of

#: :class:`NativeLanguageConstants` as the ``constants_class`` of an ``AmazonAuthConfig`` names it.
NATIVE_LANGUAGE_CONSTANTS = "amazon_products.constants.NativeLanguageConstants"


class NativeLanguageConstants(AuthConstants):
    """Request the pages of a site in its own language, e.g. German on amazon.de, instead of English.

    Set it as ``constants_class`` of the config of a session, see :data:`NATIVE_LANGUAGE_CONSTANTS`. Every request
    then sends the site's language cookie with its own language and an ``Accept-Language`` that asks for it.

    :raises ProductsError: If the site's own language is not supported, see
        :func:`amazon_products.locales.native_language_of`.
    """

    #: A class attribute of its own, so amazon-auth leaves out its English language cookie.
    REQUEST_COOKIES: dict[str, str] = {}  # noqa: RUF012, amazon-auth replaces it per instance

    def __init__(self, config: Any = None) -> None:
        super().__init__(config)
        self._apply_native_language()

    def apply_domain(self, domain: str) -> None:
        super().apply_domain(domain)
        self._apply_native_language()

    def _apply_native_language(self) -> None:
        language = native_language_of(self.BASE_URL)
        self.REQUEST_COOKIES = {language.cookie: language.locale}
        self.BASE_HEADERS = dict(self.BASE_HEADERS) | {"Accept-Language": language.accept_language}
