"""The ``amazon-products`` command.

``login``, ``logout`` and ``check-session`` are the commands of amazon-auth, so the session is shared with it.
"""

import logging
from collections.abc import Callable
from decimal import Decimal
from typing import Any, TypeVar

import click
from amazonauth.cli import IOClick, check_session, login, logout
from amazonauth.conf import AmazonAuthConfig
from amazonauth.exception import AmazonAuthError
from amazonauth.session import AmazonSession

from amazon_products.client import ProductsClient
from amazon_products.constants import NATIVE_LANGUAGE_CONSTANTS
from amazon_products.exceptions import BotChallengeError, ProductsError, SessionExpiredError
from amazon_products.models import (
    Condition,
    Language,
    OfferFilter,
    ParseError,
    ReviewFilters,
    ReviewSort,
    ReviewStars,
    SearchQuery,
    Sort,
)
from amazon_products.product_text import format_product
from amazon_products.review_text import format_reviews
from amazon_products.seller_text import format_offers, format_seller
from amazon_products.serialize import to_json
from amazon_products.text import format_filters, format_search_result

F = TypeVar("F", bound=Callable[..., Any])

#: The names of the sort orders, as ``--sort`` takes them.
SORTS = {
    "relevance": Sort.RELEVANCE,
    "price-asc": Sort.PRICE_ASC,
    "price-desc": Sort.PRICE_DESC,
    "rating": Sort.RATING,
    "newest": Sort.NEWEST,
    "bestsellers": Sort.BESTSELLERS,
}

#: The conditions of offers, as ``offers --condition`` takes them.
OFFER_CONDITIONS = {
    "new": OfferFilter.NEW,
    "used": OfferFilter.USED,
    "like-new": OfferFilter.USED_LIKE_NEW,
    "very-good": OfferFilter.USED_VERY_GOOD,
    "good": OfferFilter.USED_GOOD,
    "acceptable": OfferFilter.USED_ACCEPTABLE,
    "collectible": OfferFilter.COLLECTIBLE,
}

#: The stars of reviews, as ``reviews --stars`` takes them.
REVIEW_STARS = {
    "5": ReviewStars.FIVE,
    "4": ReviewStars.FOUR,
    "3": ReviewStars.THREE,
    "2": ReviewStars.TWO,
    "1": ReviewStars.ONE,
    "positive": ReviewStars.POSITIVE,
    "critical": ReviewStars.CRITICAL,
}

#: Exit status if some pages could not be read, so the result is incomplete.
EXIT_PARTIAL = 2


class _Group(click.Group):
    """Show errors of both packages as messages instead of tracebacks."""

    def invoke(self, ctx: click.Context) -> Any:
        try:
            return super().invoke(ctx)
        except SessionExpiredError as e:
            raise click.ClickException(
                f"{e} Sign in again with:\n  {_command(ctx, 'logout')}\n  {_command(ctx, 'login')}"
            ) from e
        except BotChallengeError as e:
            raise click.ClickException(
                f"{e} Amazon lets the requests of a signed-in session pass, sign in with:\n"
                f"  {_command(ctx, 'login')}\n"
                "If you are signed in already, wait a while before trying again."
            ) from e
        except (ProductsError, AmazonAuthError) as e:
            logging.getLogger(__name__).debug("An error occurred.", exc_info=True)
            raise click.ClickException(str(e)) from e


def _command(ctx: click.Context, name: str) -> str:
    domain = f" --domain {ctx.params['domain']}" if ctx.params.get("domain") else ""
    return f"amazon-products{domain} {name}"


@click.group(cls=_Group)
@click.option(
    "--domain",
    help="The Amazon domain, e.g. amazon.de. Defaults to the domain configured for amazon-auth.",
)
@click.option(
    "--delay",
    type=click.FloatRange(min=0),
    default=1.5,
    show_default=True,
    help="Seconds to wait between two requests. Up to half of it is added at random.",
)
@click.option(
    "--debug",
    is_flag=True,
    default=False,
    help="Log the requests to stderr and write every page to the output directory.",
)
@click.option(
    "--language",
    type=click.Choice([language.value for language in Language]),
    default=Language.ENGLISH.value,
    show_default=True,
    help="The language of the pages: English, or the site's own language (German on amazon.de).",
)
@click.option("--output-dir", help="The directory for the pages written with --debug.")
@click.pass_context
def cli(
    ctx: click.Context, domain: str | None, delay: float, debug: bool, language: str, output_dir: str | None
) -> None:
    """Search Amazon and read product details, strictly read-only.

    Searching works without signing in on some sites (e.g. amazon.com). Others (e.g. amazon.de) only answer the
    requests of a signed-in session, see the login command.
    """
    if debug:
        handler = logging.StreamHandler()
        for name in ("amazon_products", "amazonauth"):
            logging.getLogger(name).setLevel(logging.DEBUG)
            logging.getLogger(name).addHandler(handler)

    data: dict[str, Any] = {}
    if domain:
        data["domain"] = domain
    if output_dir:
        data["output_dir"] = output_dir
    conf = AmazonAuthConfig(data=data)
    ctx.ensure_object(dict)
    # The keys the commands of amazon-auth expect
    ctx.obj["conf"] = conf
    ctx.obj["amazon_session"] = AmazonSession(debug=debug, io=IOClick(), config=conf)
    ctx.obj["delay"] = delay
    ctx.obj["debug"] = debug
    ctx.obj["config_data"] = data
    ctx.obj["language"] = Language(language)


cli.add_command(login)
cli.add_command(logout)
cli.add_command(check_session)


def _client(ctx: click.Context) -> ProductsClient:
    session = ctx.obj["amazon_session"]
    if ctx.obj["language"] is Language.NATIVE:
        # A session of its own, so login, logout and check-session keep the English pages amazon-auth reads
        conf = AmazonAuthConfig(data=ctx.obj["config_data"] | {"constants_class": NATIVE_LANGUAGE_CONSTANTS})
        session = AmazonSession(debug=ctx.obj["debug"], io=IOClick(), config=conf)
    return ProductsClient(session, delay=ctx.obj["delay"])


def _filter(value: str) -> tuple[str, str]:
    group, separator, label = value.partition("=")
    if not separator or not group.strip() or not label.strip():
        raise click.BadParameter(f"{value!r} is not GROUP=LABEL, e.g. 'Brands=Anker'.", param_hint="--filter")
    return group.strip(), label.strip()


def query_options(command: F) -> F:
    """The options of a search, shared by ``search`` and ``filters``."""
    options = [
        click.argument("keywords"),
        click.option("--category", metavar="ALIAS", help="Search in a department, by its alias (see filters)."),
        click.option("--node", metavar="ID", help="Search in a category, by its browse node ID."),
        click.option("--min-price", type=click.FloatRange(min=0), help="The lowest price."),
        click.option("--max-price", type=click.FloatRange(min=0), help="The highest price."),
        click.option("--brand", "brands", multiple=True, metavar="NAME", help="Only this brand. Repeatable: any of."),
        click.option("--min-rating", type=click.IntRange(1, 4), help="The lowest average rating in stars."),
        click.option("--prime", is_flag=True, default=False, help="Only products with Prime delivery."),
        click.option(
            "--condition", type=click.Choice([c.value for c in Condition]), help="Only products in this condition."
        ),
        click.option("--deals", is_flag=True, default=False, help="Only deals and discounts."),
        click.option("--seller", "sellers", multiple=True, metavar="ID", help="Only this seller. Repeatable: any of."),
        click.option(
            "--filter",
            "filters",
            multiple=True,
            metavar="GROUP=LABEL",
            help="Any filter of the results page by group and label, e.g. 'Brands=Anker'. Repeatable.",
        ),
        click.option(
            "--refine",
            "refinements",
            multiple=True,
            metavar="KEY:VALUE",
            help="A filter value as the filters command lists it, e.g. p_123:3271. Repeatable.",
        ),
        click.option("--sort", type=click.Choice(list(SORTS)), help="The order of the results."),
    ]
    for option in reversed(options):
        command = option(command)
    return command


def _decimal(value: float | None) -> Decimal | None:
    return Decimal(str(value)) if value is not None else None


def _query(options: dict[str, Any]) -> SearchQuery:
    """The query of the options of :func:`query_options`."""
    return SearchQuery(
        keywords=options["keywords"],
        category=options["category"],
        node=options["node"],
        min_price=_decimal(options["min_price"]),
        max_price=_decimal(options["max_price"]),
        brands=list(options["brands"]),
        min_rating=options["min_rating"],
        prime=options["prime"],
        condition=Condition(options["condition"]) if options["condition"] else None,
        deals=options["deals"],
        sellers=list(options["sellers"]),
        filters=[_filter(value) for value in options["filters"]],
        refinements=list(options["refinements"]),
        sort=SORTS[options["sort"]] if options["sort"] else None,
    )


@cli.command()
@query_options
@click.option("--pages", type=click.IntRange(min=1), default=1, show_default=True, help="The most pages to load.")
@click.option("--max-results", type=click.IntRange(min=1), help="The most results to show.")
@click.option("--exclude-sponsored", is_flag=True, default=False, help="Leave out sponsored results (ads).")
@click.option("--json", "as_json", is_flag=True, default=False, help="Print JSON.")
@click.pass_context
def search(ctx: click.Context, /, as_json: bool, **options: Any) -> None:
    """Search for KEYWORDS, with any filters of the results page."""
    paging = {name: options.pop(name) for name in ("pages", "max_results", "exclude_sponsored")}
    result = _client(ctx).search(_query(options), **paging)
    click.echo(to_json(result) if as_json else format_search_result(result))
    _exit_if_partial(ctx, result.parse_errors)


def _exit_if_partial(ctx: click.Context, errors: list[ParseError]) -> None:
    """Report the pages that could not be read, and exit with :data:`EXIT_PARTIAL` if there are any."""
    if errors:
        for error in errors:
            saved = f", page saved to {error.html_path}" if error.html_path else ""
            click.echo(f"Error: {error.message} (page: {error.url}){saved}", err=True)
        click.echo("The result is incomplete, see parse_errors.", err=True)
        ctx.exit(EXIT_PARTIAL)


@cli.command()
@query_options
@click.option("--json", "as_json", is_flag=True, default=False, help="Print JSON.")
@click.pass_context
def filters(ctx: click.Context, /, as_json: bool, **query: Any) -> None:
    """List the filters of the results page of KEYWORDS, with their values for --refine, and the departments."""
    result = _client(ctx).filters(_query(query))
    click.echo(to_json(result) if as_json else format_filters(result))


@cli.command()
@click.argument("asin_or_url", metavar="ASIN_OR_URL")
@click.option("--json", "as_json", is_flag=True, default=False, help="Print JSON.")
@click.pass_context
def product(ctx: click.Context, asin_or_url: str, as_json: bool) -> None:
    """Show the details of a product, by its ASIN or the URL of its page."""
    result = _client(ctx).product(asin_or_url)
    click.echo(to_json(result) if as_json else format_product(result))


@cli.command()
@click.argument("asin_or_url", metavar="ASIN_OR_URL")
@click.option(
    "--condition",
    "conditions",
    multiple=True,
    type=click.Choice(list(OFFER_CONDITIONS)),
    help="Only offers in this condition. Repeatable: any of.",
)
@click.option("--prime", is_flag=True, default=False, help="Only offers with Prime delivery.")
@click.option("--free-shipping", is_flag=True, default=False, help="Only offers with free delivery.")
@click.option("--pages", type=click.IntRange(min=1), default=1, show_default=True, help="The most pages to load.")
@click.option("--json", "as_json", is_flag=True, default=False, help="Print JSON.")
@click.pass_context
def offers(ctx: click.Context, /, asin_or_url: str, as_json: bool, **options: Any) -> None:
    """List the offers of a product by all sellers, by its ASIN or the URL of its page.

    With filters, the featured offer is left out, as Amazon shows it whatever the filters.
    """
    chosen = [OFFER_CONDITIONS[condition] for condition in options["conditions"]]
    if options["prime"]:
        chosen.append(OfferFilter.PRIME)
    if options["free_shipping"]:
        chosen.append(OfferFilter.FREE_SHIPPING)
    result = _client(ctx).offers(asin_or_url, filters=chosen, pages=options["pages"])
    click.echo(to_json(result) if as_json else format_offers(result))
    _exit_if_partial(ctx, result.parse_errors)


@cli.command()
@click.argument("seller_id_or_url", metavar="ID_OR_URL")
@click.option("--json", "as_json", is_flag=True, default=False, help="Print JSON.")
@click.pass_context
def seller(ctx: click.Context, seller_id_or_url: str, as_json: bool) -> None:
    """Show the profile of a seller: ratings, business details and the latest feedback, by its ID or a URL with it."""
    result = _client(ctx).seller(seller_id_or_url)
    click.echo(to_json(result) if as_json else format_seller(result))


@cli.command()
@click.argument("asin_or_url", metavar="ASIN_OR_URL")
@click.option(
    "--sort",
    type=click.Choice([sort.value for sort in ReviewSort]),
    help="The order of the reviews. Amazon shows the most helpful first.",
)
@click.option(
    "--stars",
    type=click.Choice(list(REVIEW_STARS)),
    help="Only reviews with these stars: 1 to 5, positive (4 and 5) or critical (1 to 3).",
)
@click.option("--verified", is_flag=True, default=False, help="Only reviews of verified purchases.")
@click.option("--media", is_flag=True, default=False, help="Only reviews with pictures or videos.")
@click.option(
    "--current-format",
    is_flag=True,
    default=False,
    help="Only reviews of this variant of the product (e.g. its colour), not of all variants.",
)
@click.option("--search", "keywords", metavar="TEXT", help="Only reviews that contain TEXT.")
@click.option("--pages", type=click.IntRange(min=1), default=1, show_default=True, help="The most pages to load.")
@click.option("--json", "as_json", is_flag=True, default=False, help="Print JSON.")
@click.pass_context
def reviews(ctx: click.Context, /, asin_or_url: str, as_json: bool, **options: Any) -> None:
    """List the reviews of a product, by its ASIN or the URL of its page. Ten reviews make a page.

    Amazon only shows them to a signed-in session, see the login command.
    """
    filters = ReviewFilters(
        sort=ReviewSort(options["sort"]) if options["sort"] else None,
        stars=REVIEW_STARS[options["stars"]] if options["stars"] else None,
        verified=options["verified"],
        media=options["media"],
        current_format=options["current_format"],
        keywords=options["keywords"],
    )
    result = _client(ctx).reviews(asin_or_url, filters=filters, pages=options["pages"])
    click.echo(to_json(result) if as_json else format_reviews(result))
    _exit_if_partial(ctx, result.parse_errors)
