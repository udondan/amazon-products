#!/usr/bin/env python
"""Scan pages for text that looks like personal data.

The fixture scripts only keep what they recognize, so this scan looks for what it may have missed: e-mail addresses,
phone numbers, order and session numbers, customer IDs, names after "Hello", "Deliver to" or "review by", postcodes
next to a town, product names in links, per-session values (e.g. ``anti-csrftoken-a2z``, ``sbo``, ``pd_rd_w``) in a
query, in JSON and in class names, and promotion IDs. Streams of updates of a page (JSON arrays separated by ``&&&``)
are scanned as the HTML they hold. Of JSON, a page of its own or in a script of a page, every text is scanned. It
cannot be complete and reports false positives, so it only warns. Always check the pages yourself as well.

Findings are printed masked, never in full, so the output can be shared.

Usage:

    python scripts/privacy_scan.py tests/fixtures/de/*.html
"""

import argparse
import json
import re
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, NamedTuple

from bs4 import BeautifulSoup

#: Placeholders for personal data that fixtures may use instead of real values
FAKE_VALUES = {
    "Max Mustermann",
    "Musterstraße 1",
    "10115 Berlin",
    "kunde@example.com",
    "A1B2C3D4E5F6G7",
    "000-0000000-0000000",
    "+00 000000000",
}
#: Public IDs that look like customer IDs: the marketplace IDs of the Amazon sites and Amazon EU as a seller
PUBLIC_IDS = {
    "A1PA6795UKMFR9", "A3JWKAKR8XB7XF", "ATVPDKIKX0DER", "A1F83G8C2ARO7P", "A13V1IB3VIYZZH", "A1RKKUPIHCS9HS",
    "APJ6JRA9NG5V4", "A1805IZSGTT6HS", "A2NODRKZP88ZB9", "A1C3SOZRARQ6R3", "A2Q3Y263D00KWC", "A1AM78C64UM0Y8",
    "A2EUQ1WTGCTBG2", "A39IBJ37TRP1C6", "A21TJRUUN4KGV", "A1VC38T7YXB528", "A19VAU5U5O7RUS", "A17E79C6D8DWNP",
    "A2VIGQ35RCS4UG", "ARBP9OOSHTCHU", "A33AVAJ2PDY3EV", "AE08WJ6YKNBMC", "AMEN7PMS3EDWL", "A28R8C7NBKEWEA",
}  # fmt: skip
ORDER_NUMBER = "order or session number"
SESSION_VALUE = "per-session value"
CHECKS = [
    ("e-mail address", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}", re.IGNORECASE)),
    (
        "phone number",
        re.compile(r"(?<![\w.,/-])(?:\+\d{1,3}[ \xa0]?|0)\d{2,5}[ \xa0/-]?\d{3,}(?:[ \xa0-]\d{2,})*(?![\w.,/-])"),
    ),
    (
        "North American phone number",
        re.compile(r"(?<![\w.,/+-])(?:1[ .-])?(?:\(\d{3}\) ?|\d{3}[ .-])\d{3}[ .-]\d{4}(?![\w.,/-])"),
    ),
    # Order numbers in their dashed formats and as 19 digits, split to keep each pattern simple
    (ORDER_NUMBER, re.compile(r"(?<![A-Z0-9-])(?:[A-Z0-9]{3}-\d{7}|\d{4}-\d{6})-\d{7}(?![A-Z0-9-])")),
    (ORDER_NUMBER, re.compile(r"(?<![A-Z0-9-])\d{19}(?![A-Z0-9-])")),
    ("customer ID", re.compile(r"(?<![A-Za-z0-9])A[0-9A-Z]{11,13}(?![A-Za-z0-9])")),
    (
        "name",
        re.compile(
            r"\b(?:Hello|Hi|Deliver(?:ing)? to|Ship to|Recipient)\b[,:]?[ \xa0]+"
            r"([A-ZÄÖÜ][\w.'-]+(?:[ \xa0][A-ZÄÖÜ][\w.'-]+)*)"
        ),
    ),
    # The name of a reviewer in a label such as "Report review by <name>", unless it is the placeholder
    ("reviewer name", re.compile(r"\breview by[ \xa0]+(?!Reviewer \d+$)(\S.*)", re.IGNORECASE)),
    ("reviewer name", re.compile(r"\bRezension von[ \xa0]+(?!Reviewer \d+[ \xa0])(\S.*?)[ \xa0]+melden\b")),
    # The name of a customer in the byline of a rating of a seller, unless it is the placeholder
    (
        "customer name",
        re.compile(
            r"\b(?:By|Von)[ \xa0]+(?!Customer \d+[ \xa0])(\S.*?)[ \xa0]+(?:on|am)[ \xa0]+(?:\d|[A-Z][a-z]+ \d)"
        ),
    ),
    (
        "postcode and town",
        re.compile(
            r"(?<![\w-])(?:\d{4,5}|[A-Z]{1,2}\d[A-Z\d]?[ \xa0]\d[A-Z]{2})"
            r"[ \xa0]+[A-ZÄÖÜ][a-zäöüß]{2,}(?:[ -][A-ZÄÖÜ][a-zäöüß]+)?\b"
        ),
    ),
    ("product name in a link", re.compile(r"(?<=[^/])/(?!-/)(?![a-z]{2}(?:_[A-Z]{2})?/)([^/\"'\s?#<>]+)/dp/")),
    # Per-session values in a query ("key=value"), in JSON ("\"key\":\"value\"") and in class names ("key-value")
    (
        SESSION_VALUE,
        re.compile(
            r"(?<![\w-])(?:anti-csrftoken-a2z|csrf\w*|sbo|sku|pd_rd_(?:r|w|wg)|pf_rd_r|tok|rid)"
            r"(?:=|\"\s*:\s*\")([^&;\"'\s<>]+)"
        ),
    ),
    (SESSION_VALUE, re.compile(r"(?<![\w-])(?:pd_rd_(?:r|w|wg)|pf_rd_r)-([\w-]+)")),
    ("promotion ID", re.compile(r"(?:amzn1\.promotion\.|promotionId=)([A-Z0-9]{10,16})\b")),
]
#: Words after "Hello" or "Deliver to" that are no names
NOT_NAMES = {"Sign", "Select", "Your", "Amazon", "Choose", "Update", "Check", "Prime"}


class Finding(NamedTuple):
    kind: str
    masked: str
    context: str


def mask(value: str) -> str:
    return f"{value[:2]}…({len(value)} chars)"


def _texts(html: str) -> Iterator[str]:
    """The visible text, the attribute values and the texts in scripts with JSON, without other scripts and styles,
    whose numbers are mostly IDs."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all("script", type="application/json"):
        yield from _json_texts(_json(tag.get_text()))
    for tag in soup(["script", "style"]):
        tag.decompose()
    yield re.sub(r"\s+", " ", soup.get_text(" "))
    for tag in soup.find_all(True):
        for value in tag.attrs.values():
            yield " ".join(value) if isinstance(value, list) else str(value)


def _json(text: str) -> dict[str, Any] | None:
    """The JSON object in ``text``, ``None`` if it is something else."""
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _json_texts(data: Any, key: str = "") -> Iterator[str]:
    """Every text in ``data``, as ``key=text`` if it has a key, so that the checks see the names of the values."""
    if isinstance(data, str):
        text = re.sub(r"\s+", " ", data)
        yield f"{key}={text}" if key else text
    elif isinstance(data, dict):
        for name, value in data.items():
            yield from _json_texts(value, name)
    elif isinstance(data, list):
        for value in data:
            yield from _json_texts(value)


def _unstream(text: str) -> str:
    """The HTML of a stream of updates of a page (JSON arrays separated by ``&&&``), or ``text`` if it is none."""
    chunks = [chunk.strip() for chunk in text.split("&&&") if chunk.strip()]
    try:
        commands = [json.loads(chunk) for chunk in chunks]
    except ValueError:
        return text
    return "\n".join(str(part) for command in commands if isinstance(command, list) for part in command)


def scan(html: str) -> list[Finding]:
    findings: dict[tuple[str, str], Finding] = {}
    data = _json(html)
    for text in _texts(_unstream(html)) if data is None else _json_texts(data):
        matches = list(_matches(text))
        spans = [match.span(match.lastindex or 0) for _, _, match in matches]
        for kind, value, match in matches:
            if (kind, value) not in findings:
                findings[(kind, value)] = Finding(kind, mask(value), _context(text, match, spans))
    return list(findings.values())


def _context(text: str, match: re.Match[str], spans: list[tuple[int, int]]) -> str:
    """The text around ``match``, with every value found in the text masked, not only the one of the match."""
    start, end = max(0, match.start() - 40), match.end() + 20
    # Widen the context to whole values, so that none is cut and shown in part
    for value_start, value_end in spans:
        if value_start < start < value_end:
            start = value_start
        if value_start < end < value_end:
            end = value_end
    context = ""
    position = start
    for value_start, value_end in sorted({span for span in spans if start <= span[0] and span[1] <= end}):
        if value_start >= position:
            context += text[position:value_start] + "<X>"
        position = max(position, value_end)
    return context + text[position:end]


def _matches(text: str) -> Iterator[tuple[str, str, re.Match[str]]]:
    """The kind, the value and the match of the personal data in ``text``."""
    for kind, regex in CHECKS:
        for match in regex.finditer(text):
            value = match.group(match.lastindex or 0)
            before = text[max(0, match.start() - 40) : match.start()]
            if not _ignored(kind, value, match.group(0), before):
                yield kind, value, match


#: Per kind of finding, the values that are no personal data, given the value, the whole match and the text before
_NOT_PERSONAL: dict[str, Callable[[str, str, str], bool]] = {
    "customer ID": lambda value, whole, before: (
        value in PUBLIC_IDS
        or not any(c.isdigit() for c in value[1:])
        or re.search(r"promotionId=$", before, re.IGNORECASE) is not None
        # The public ID of a seller, in the seller filter of a search
        or re.search(r"p_6(?:/|:|%3A)$", before, re.IGNORECASE) is not None
    ),
    "name": lambda value, whole, before: value.split()[0] in NOT_NAMES,
    ORDER_NUMBER: lambda value, whole, before: set(value) <= {"0", "-"},
    # The placeholders of the fixtures
    SESSION_VALUE: lambda value, whole, before: value in {"REDACTED", "csrf-token"},
    # A year before a word, or the fake card digits before a word
    "postcode and town": lambda value, whole, before: re.match(r"(?:19|20)\d\d\b|1234\b", whole) is not None,
}


def _ignored(kind: str, value: str, whole: str, before: str) -> bool:
    not_personal = _NOT_PERSONAL.get(kind)
    return (
        any(fake in whole for fake in FAKE_VALUES)
        or "TEST" in value
        or "example." in value
        or (not_personal is not None and not_personal(value, whole, before))
    )


def report(path: str | Path, html: str | None = None) -> int:
    """Print the findings of one page and return how many there were."""
    if html is None:
        html = Path(path).read_text(encoding="utf-8")
    findings = scan(html)
    for finding in findings:
        print(f"WARN {path}: possible {finding.kind} {finding.masked}: …{finding.context}…")
    return len(findings)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pages", nargs="+", help="The pages to scan")
    args = parser.parse_args()
    count = sum(report(page) for page in args.pages)
    print(f"{count} possible personal data found." if count else "Nothing found. Check the pages yourself as well.")
    sys.exit(1 if count else 0)


if __name__ == "__main__":
    main()
