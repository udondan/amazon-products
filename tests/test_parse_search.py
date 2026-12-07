from decimal import Decimal

import pytest
from bs4 import BeautifulSoup

from amazon_products.exceptions import CaptchaError, PageStructureError, SessionExpiredError
from amazon_products.locales.base import ProductsLocale
from amazon_products.models import Category, FilterOption, Money
from amazon_products.parse.filters import parse_categories, parse_filters, parse_sorts
from amazon_products.parse.search import parse_search_page, parse_search_result
from amazon_products.parse.util import attr_of, text_of
from tests.conftest import (
    CAPTCHA_PAGE,
    COM_BASE_URL,
    COM_SEARCH,
    DE_ANKER,
    DE_BASE_URL,
    DE_FOUR_STARS,
    DE_PRIME,
    DE_SEARCH,
    DE_SEARCH_FILTERED,
    DE_SEARCH_PAGE_2,
    HTML_PARSER,
    soup_of,
)

URL = f"{DE_BASE_URL}/s?k=usb+c+kabel"
SORTS = ["price-asc-rank", "price-desc-rank", "review-rank", "date-desc-rank", "exact-aware-popularity-rank"]


def eur(amount: str) -> Money:
    return Money(Decimal(amount), "EUR")


def test_search_page_de(de: ProductsLocale) -> None:
    page = parse_search_page(soup_of(DE_SEARCH), URL, 1, DE_BASE_URL, de)
    assert (page.url, page.page) == (URL, 1)
    assert len(page.items) == 22
    assert [item.position for item in page.items] == list(range(1, 23))
    assert (page.total_results, page.total_results_more, page.has_next_page) == (20000, True, True)

    first = page.items[0]
    assert first.asin == "B0GX5WF5B9"
    assert first.title.startswith("LISEN 240W USB C Kabel, PD 3.1 USB C Ladekabel")
    assert first.url == f"{DE_BASE_URL}/dp/B0GX5WF5B9"
    assert first.sponsored
    assert first.image_url is not None and first.image_url.startswith("https://m.media-amazon.com/images/I/")
    assert (first.price, first.list_price, first.list_price_label) == (eur("10.98"), eur("12.99"), "RRP")
    assert (first.unit_price, first.unit) == (eur("2.75"), "count")
    assert (first.rating, first.rating_count) == (Decimal("4.6"), 15658)
    assert first.bought_past_month == "3K+ bought in past month"
    assert first.prime
    assert first.badges == ["Limited time deal"]
    assert first.savings == "Savings Buy 4, save 5%"
    assert first.delivery == "FREE delivery Today 11:00 - 15:00 on €29 of qualifying items"
    assert first.other_offers is None

    assert page.items[1].list_price_label == "Was"
    assert page.items[2].list_price is None and page.items[2].unit_price is None
    fifth = page.items[4]
    assert not fifth.sponsored
    assert fifth.badges == ["Best Seller in USB Cables"]
    assert fifth.other_offers == "More buying choices €9.14 (6+ used & new offers)"
    assert [item.coupon for item in page.items if item.coupon]


def test_search_page_de_filters(de: ProductsLocale) -> None:
    page = parse_search_page(soup_of(DE_SEARCH), URL, 1, DE_BASE_URL, de)
    groups = {group.key: group for group in page.filters}
    assert groups["p_85"].title == "Delivery"
    assert groups["p_85"].options == [FilterOption("All Prime", DE_PRIME)]
    assert groups["p_72"].options == [FilterOption("4 Stars & Up", DE_FOUR_STARS)]
    assert groups["p_123"].title == "Brands"
    assert groups["p_123"].options[0] == FilterOption("Anker", DE_ANKER)
    assert groups["p_n_g-101014941094111"].title == "Length"
    assert not [option for group in page.filters for option in group.options if option.active]
    # Departments are only listed in a department
    assert "n" not in groups


def test_search_page_de_filtered(de: ProductsLocale) -> None:
    page = parse_search_page(soup_of(DE_SEARCH_FILTERED), URL, 1, DE_BASE_URL, de)
    assert (len(page.items), page.total_results, page.total_results_more) == (27, 82, False)
    active = [(group.key, option.label) for group in page.filters for option in group.options if option.active]
    assert active == [("p_72", "4 Stars & Up"), ("p_123", "Anker"), ("n", "Computer & Accessories")]
    groups = {group.key: group for group in page.filters}
    # The price buckets have positions as IDs, their values are in the links
    assert [option.value for option in groups["p_36"].options] == [
        "p_36:-2500",
        "p_36:2500-6000",
        "p_36:6000-9000",
        "p_36:9000-15000",
        "p_36:15000-",
    ]
    assert groups["p_36"].title == "Price"
    assert groups["n"].title == "Department"
    assert groups["n"].options[1] == FilterOption("Barebone PCs", "n:430160031")
    assert groups["p_6"].options[0] == FilterOption("AnkerDirect DE", "p_6:A2PGPJL0BBLHLX")
    assert [option.label for option in groups["p_n_condition-type"].options] == ["New", "Used"]
    assert groups["p_n_deal_type"].options[0].label == "All Savings"


def test_search_page_2(de: ProductsLocale) -> None:
    page = parse_search_page(soup_of(DE_SEARCH_PAGE_2), f"{URL}&page=2", 2, DE_BASE_URL, de)
    assert (page.page, len(page.items), page.has_next_page) == (2, 22, True)
    assert page.items[0].position == 1


def test_search_page_com(com: ProductsLocale) -> None:
    page = parse_search_page(soup_of(COM_SEARCH), f"{COM_BASE_URL}/s?k=usb+c+cable", 1, COM_BASE_URL, com)
    assert (len(page.items), page.total_results, page.total_results_more) == (22, 40000, True)
    first = page.items[0]
    assert first.url == f"{COM_BASE_URL}/dp/B0GR4NWPRH"
    # Shown in the currency of the visitor's country, not the site's
    assert (first.price, first.unit_price, first.unit) == (eur("12.97"), eur("6.49"), "count")
    assert not first.prime
    assert first.delivery == "Delivery Thu, Dec 17"
    third = page.items[2]
    assert (third.list_price, third.list_price_label) == (eur("9.26"), "List")
    assert third.badges == ["Overall Pick", "#1 Top Rated"]
    assert third.savings == "Save 5% on 3 select item(s)"
    assert third.bought_past_month == "10K+ bought in past month"
    assert page.items[1].unit == "feet"
    assert [item.coupon for item in page.items if item.coupon]
    assert {group.key for group in page.filters} >= {"p_72", "p_123", "p_n_deal_type", "p_n_condition-type"}


def test_categories_and_sorts() -> None:
    soup = soup_of(DE_SEARCH)
    categories = parse_categories(soup)
    assert len(categories) == 52
    assert categories[0] == Category("aps", "All Departments")
    assert Category("computers", "Computers & Accessories") in categories
    assert parse_sorts(soup) == ["relevanceblender", *SORTS]
    # In a department, relevance has another value
    assert parse_sorts(soup_of(DE_SEARCH_FILTERED)) == ["relevancerank", *SORTS]


def test_search_page_without_results_area(de: ProductsLocale) -> None:
    soup = BeautifulSoup("<html><body><div id='other'></div></body></html>", HTML_PARSER)
    with pytest.raises(PageStructureError) as error:
        parse_search_page(soup, URL, 1, DE_BASE_URL, de)
    assert error.value.selector == ".s-main-slot"
    assert error.value.message == "The page has no search results area"
    assert str(error.value) == f"The page has no search results area (page: {URL})"


def test_search_page_without_anything(de: ProductsLocale) -> None:
    """A page with an empty results area: no results, no count, no filters and no next page."""
    soup = BeautifulSoup(
        "<div class='s-main-slot'><div data-component-type='s-search-result' data-asin=''></div></div>", HTML_PARSER
    )
    page = parse_search_page(soup, URL, 1, DE_BASE_URL, de)
    assert (page.items, page.filters, page.total_results, page.total_results_more) == ([], [], None, False)
    assert not page.has_next_page
    assert parse_categories(soup) == [] and parse_sorts(soup) == []


@pytest.mark.parametrize(
    ("html", "error"),
    [
        (CAPTCHA_PAGE, CaptchaError),
        ("<form name='signIn'><input id='ap_email'></form>", SessionExpiredError),
    ],
)
def test_search_page_not_the_page(de: ProductsLocale, html: str, error: type[Exception]) -> None:
    with pytest.raises(error, match=r"\(page: https://www\.amazon\.de/s\?k=usb\+c\+kabel\)"):
        parse_search_page(BeautifulSoup(html, HTML_PARSER), URL, 1, DE_BASE_URL, de)


def test_search_result_minimal(de: ProductsLocale) -> None:
    """A result without anything but its ASIN, as a placeholder of a product would be."""
    tag = BeautifulSoup(
        "<div class='AdHolder'><div data-cy='price-recipe'><span>RRP:</span>"
        "<span class='a-price a-text-price'><span class='a-offscreen'>€1.00</span></span></div>"
        "<div data-cy='reviews-block'><a aria-label='See all reviews'></a><span class='a-color-secondary'></span>"
        "<span class='a-color-secondary'>Amazon's Choice</span></div></div>",
        HTML_PARSER,
    ).div
    assert tag is not None
    item = parse_search_result(tag, "B000000000", 1, DE_BASE_URL, de)
    assert (item.title, item.sponsored, item.price, item.rating, item.rating_count) == (
        "B000000000",
        True,
        None,
        None,
        None,
    )
    # A unit price without unit
    assert (item.unit_price, item.unit) == (eur("1.00"), None)
    assert item.bought_past_month is None
    assert (item.badges, item.coupon, item.savings, item.delivery) == ([], None, None, None)


def test_filters_without_options() -> None:
    soup = BeautifulSoup(
        "<div id='s-refinements'>"
        "<span id='p_1-title'>Empty</span>"
        "<span id='p_2-title'></span><ul><li id='p_2/1'><a class='s-navigation-item'>One</a></li></ul>"
        "<div id='filter-p_3'></div><ul><li id='p_3/1'><span></span></li></ul>"
        "<div id='filter-p_36'><span class='sf-refinement-heading'>Price</span></div>"
        "<ul><li id='p_36/dynamic-picker-0'><a class='s-navigation-item' href='/s?k=x&rh=p_72%3A1'>Up to €5</a></li>"
        "<li id='p_36/dynamic-picker-1'><span>€5 & above</span></li></ul>"
        "</div>",
        HTML_PARSER,
    )
    groups = parse_filters(soup)
    # A group without title is named by its key, groups without heading or valid options are left out
    assert [(group.key, group.title) for group in groups] == [("p_2", "p_2")]
    assert groups[0].options == [FilterOption("One", "p_2:1")]


def test_filter_option_states() -> None:
    soup = BeautifulSoup(
        "<div id='s-refinements'><span id='p_9-title'>Group</span><ul>"
        "<li id='p_9/1'><a class='s-navigation-item' aria-current='true'>Current</a></li>"
        "<li id='p_9/2'><a class='s-navigation-item'><input type='checkbox' checked>Checked</a></li>"
        "<li id='p_9/3'><span>No link</span></li>"
        "<li id='p_9/4'><a class='s-navigation-item'></a></li>"
        "<li id='p_9/5'><a class='s-navigation-item' aria-current='false'>Inactive</a></li>"
        "</ul></div>",
        HTML_PARSER,
    )
    options = parse_filters(soup)[0].options
    assert [(option.label, option.active) for option in options] == [
        ("Current", True),
        ("Checked", True),
        ("No link", True),
        ("Inactive", False),
    ]


def test_util() -> None:
    tag = BeautifulSoup("<p class='a b'> x\xa0 y </p><p></p>", HTML_PARSER).p
    assert text_of(tag) == "x y"
    assert text_of(None) is None
    assert text_of(BeautifulSoup("<p> </p>", HTML_PARSER).p) is None
    assert attr_of(tag, "class") == "a b"
    assert attr_of(tag, "id") is None
    assert attr_of(None, "id") is None
