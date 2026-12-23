"""The parts of the fixtures of pages of reviews: the page of all reviews of a product, the stream of a later page,
and the reviewers of any page, see ``extract_fixtures.py``."""

import json
import re
from typing import Any

from bs4 import BeautifulSoup, Tag
from fixture_clean import HTML_PARSER, clean

from amazon_products.parse import selectors
from amazon_products.parse.reviews import STREAM_SEPARATOR

#: The parts of the page of all reviews the parser reads, besides the reviews and the button to the next page
REVIEWS_PARTS = [
    selectors.REVIEWS_PRODUCT_LINK,
    selectors.REVIEWS_RATING,
    selectors.REVIEWS_RATING_COUNT,
    "#histogramTable",
    selectors.REVIEWS_COUNT,
]
#: The attributes that hold text for people
TEXT_ATTRIBUTES = {"aria-label", "alt", "title"}
#: A label with the name of a reviewer, e.g. "Report review by <name>". Group: the text before the name.
REVIEW_BY = re.compile(r"(\breview by ).+", re.IGNORECASE)
#: The placeholder of the token the next pages of reviews are requested with
CSRF_PLACEHOLDER = "csrf-token"
#: The placeholder of the position of the next page of reviews, e.g. ``page-2-token``
PAGE_POSITION_PLACEHOLDER = "page-{number}-token"
#: The number and the position of the next page, in the path a page that builds its reviews from JSON requests it with
DATA_PAGE_NUMBER = re.compile(r"(?<=[?&]pageNumber=)\d+")
DATA_POSITION = re.compile(r"(?<=[?&]nextPageToken=)[^&]*")
#: The fields of the data of a page that builds its reviews from JSON that the parser reads
RATINGS_FIELDS = ["summaryAvailable", "rating", "ratingCount", "histogram"]
REVIEW_FIELDS = [
    "id",
    "authorDisplayName",
    "rating",
    "title",
    "body",
    "dateText",
    "verifiedPurchase",
    "variationText",
    "helpfulCount",
]
#: The pictures of reviewers
REVIEWER_AVATARS = ".a-profile-avatar"


def extract_reviews(raw: BeautifulSoup, body: Tag) -> None:
    for selector in REVIEWS_PARTS:
        if (part := raw.select_one(selector)) is not None:
            body.append(clean(part))
    reviews = Tag(name="div", attrs={"id": selectors.REVIEWS_LIST.removeprefix("#")})
    for review in raw.select(f"{selectors.REVIEWS_LIST} {selectors.PRODUCT_REVIEW}"):
        reviews.append(clean(review))
    if (no_reviews := raw.select_one(".no-reviews-section")) is not None:
        reviews.append(clean(no_reviews))
    body.append(reviews)
    paging = Tag(name="div", attrs={"id": selectors.REVIEWS_STREAM_PAGING.removeprefix("#")})
    if (button := raw.select_one(selectors.REVIEWS_SHOW_MORE)) is not None:
        paging.append(clean(button))
    body.append(paging)
    body.append(reviews_state(raw))
    anonymize_reviewers(body)
    anonymize_paging(body)


def reviews_state(raw: BeautifulSoup) -> Tag:
    """The settings of the page with only the path of the next pages, and a placeholder token."""
    state = json.loads(raw.select_one(selectors.REVIEWS_STATE)["data-state"])  # type: ignore[index, arg-type]
    data = {"reviewsAjaxUrl": state["reviewsAjaxUrl"], "reviewsCsrfToken": CSRF_PLACEHOLDER}
    return Tag(
        name="span",
        attrs={"id": selectors.REVIEWS_STATE.split("[")[0].removeprefix("#"), "data-state": json.dumps(data)},
    )


def extract_stream(text: str) -> str:
    """A later page of reviews with only the reviews it appends and the button to the page after it."""
    commands = []
    for chunk in text.split(STREAM_SEPARATOR):
        if not chunk.strip():
            continue
        command = json.loads(chunk)
        if len(command) < 3 or command[1] not in (selectors.REVIEWS_STREAM_LIST, selectors.REVIEWS_STREAM_PAGING):
            continue
        part = BeautifulSoup(command[2], HTML_PARSER)
        if command[1] == selectors.REVIEWS_STREAM_LIST:
            kept = [clean(review) for review in part.select(selectors.PRODUCT_REVIEW)]
        else:
            kept = [clean(button) for button in part.select(selectors.REVIEWS_SHOW_MORE)]
        wrapper = BeautifulSoup("<div></div>", HTML_PARSER)
        for tag in kept:
            wrapper.div.append(tag)  # type: ignore[union-attr]
        anonymize_reviewers(wrapper)
        anonymize_paging(wrapper)
        html = "".join(str(tag) for tag in wrapper.div.contents)  # type: ignore[union-attr]
        commands.append(json.dumps([command[0], command[1], html]))
    commands.append(json.dumps(["loaded"]))
    return f"\n{STREAM_SEPARATOR}\n".join(commands) + "\n"


def anonymize_paging(tag: Tag) -> None:
    """Replace the position of the next page of reviews, a token that scanners take for a secret, by a placeholder."""
    for button in tag.select(selectors.REVIEWS_SHOW_MORE):
        state = json.loads(str(button["data-reviews-state-param"]))
        state["nextPageToken"] = PAGE_POSITION_PLACEHOLDER.format(number=state["pageNumber"])
        button["data-reviews-state-param"] = json.dumps(state)


def extract_data_page(raw: BeautifulSoup, body: Tag) -> None:
    """The page of all reviews that builds its reviews from JSON: its two scripts with the data the parser reads."""
    scripts = [selectors.REVIEWS_DATA, selectors.REVIEWS_HOST_DATA]
    data, host = (script_data(raw, selector) for selector in scripts)
    for selector, value in zip(scripts, reduce_data(data, host), strict=True):
        script = Tag(name="script", attrs={"type": "application/json", "id": selector.partition("#")[2]})
        # As Amazon does, so that no text can end the script
        script.string = json.dumps(value, ensure_ascii=False, indent=1).replace("<", "\\u003c")
        body.append(script)


def script_data(raw: BeautifulSoup, selector: str) -> dict[str, Any]:
    """The data of a script with JSON, empty if the page does not have it."""
    script = raw.select_one(selector)
    data: dict[str, Any] = json.loads(script.string or "{}") if script is not None else {}
    return data


def extract_data(text: str) -> str:
    """A later page of the reviews built from JSON, with the data the parser reads."""
    page = json.loads(text)
    data, host = reduce_data(page["payload"], page.get("host") or {})
    return json.dumps({"payload": data, "host": host}, ensure_ascii=False, indent=1) + "\n"


def reduce_data(data: dict[str, Any], host: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """The data the parser reads, with placeholders for the reviewers, the token and the position of the next page.

    Only the list of reviews is required, as in the parser. What else the page does not have is left out.
    """
    review_list = data["reviewList"]
    reviews = []
    for number, review in enumerate((review for review in review_list["reviews"] if isinstance(review, dict)), 1):
        kept = pick(review, REVIEW_FIELDS)
        if kept.get("authorDisplayName"):
            kept["authorDisplayName"] = f"Reviewer {number}"
        reviews.append(kept | {"images": [pick(image, ["imageUrl"]) for image in review.get("images") or []]})
    pagination = pick(data.get("pagination"), ["nextAjaxUrl"])
    # Without a next page there may be no path
    if path := pagination.get("nextAjaxUrl"):
        page_number = DATA_PAGE_NUMBER.search(path)
        position = PAGE_POSITION_PLACEHOLDER.format(number=page_number[0] if page_number else "next")
        pagination["nextAjaxUrl"] = DATA_POSITION.sub(position, path)
    reduced = {
        "product": pick(data.get("product"), ["productTitle"]),
        "ratings": pick(data.get("ratings"), RATINGS_FIELDS),
        "reviewList": {"reviews": reviews} | pick(review_list, ["reviewCountText"]),
        "pagination": pagination,
    }
    return reduced, {"csrfToken": CSRF_PLACEHOLDER if host.get("csrfToken") else ""}


def pick(value: Any, fields: list[str]) -> dict[str, Any]:
    """The fields of a value that it has, none if it is no object."""
    return {field: value[field] for field in fields if field in value} if isinstance(value, dict) else {}


def is_data(text: str) -> bool:
    return text.lstrip().startswith("{")


def is_stream(text: str) -> bool:
    return text.lstrip().startswith("[") and STREAM_SEPARATOR in text


def anonymize_reviewers(body: Tag) -> None:
    """Replace the names of reviewers by placeholders, and drop their pictures and the links to their profiles."""
    for tag in body.select(REVIEWER_AVATARS):
        tag.decompose()
    for number, review in enumerate(body.select(selectors.PRODUCT_REVIEW), 1):
        placeholder = f"Reviewer {number}"
        names = {name.get_text(strip=True) for name in review.select(selectors.PRODUCT_REVIEW_AUTHOR)} - {""}
        for name in review.select(selectors.PRODUCT_REVIEW_AUTHOR):
            name.string = placeholder
        # The name is in other places too, e.g. in the label "Report review by <name>" of the report link
        _replace_names(review, names, placeholder)
        for link in review.select("a[href*='/profile/'], a[href*='amzn1.account']"):
            del link["href"]


def _replace_names(review: Tag, names: set[str], placeholder: str) -> None:
    """Replace ``names``, as whole words, by ``placeholder`` in the labels of ``review``, and the name in every label
    "... review by <name>", which is also there when the author was already replaced. Attributes that are no text
    for people, e.g. ``data-hook`` and ``class``, and the texts the parser reads stay as they are."""
    patterns = [re.compile(rf"(?<!\w){re.escape(name)}(?!\w)") for name in names]

    def replace(value: str) -> str:
        for pattern in patterns:
            value = pattern.sub(placeholder, value)
        return value

    for tag in [review, *review.find_all(True)]:
        for key in TEXT_ATTRIBUTES & set(tag.attrs):
            if isinstance(value := tag[key], str):
                tag[key] = REVIEW_BY.sub(rf"\g<1>{placeholder}", replace(value))
