class ProductsError(Exception):
    """Base class of all errors of amazon-products."""


class SessionExpiredError(ProductsError):
    """The session is not signed in (anymore), but the page requires it."""


class CaptchaError(ProductsError):
    """Amazon answered with a captcha or robot check instead of the requested page."""


class BotChallengeError(CaptchaError):
    """Amazon answered with its bot protection (AWS WAF challenge or block page) instead of the requested page.

    The challenge needs JavaScript, so it is not solved here. Requests with the cookies of a signed-in session
    usually pass it.
    """


class NotFoundError(ProductsError):
    """The requested page does not exist, e.g. because the ASIN is not sold on the site."""


class FilterError(ProductsError):
    """A filter of a search could not be resolved, because the results page does not offer it."""


class PageStructureError(ProductsError):
    """A page does not have the expected structure, most likely because Amazon changed it."""

    def __init__(self, message: str, page: str | None = None, selector: str | None = None) -> None:
        super().__init__(f"{message} (page: {page})" if page else message)
        self.message = message
        self.page = page
        #: CSS selector of the element that was not found, if any.
        self.selector = selector
