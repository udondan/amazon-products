"""The texts of a page that ``privacy_scan.py`` checks: of HTML, of JSON and of a stream of updates of a page."""

import json
import re
from collections.abc import Iterator
from typing import Any

from bs4 import BeautifulSoup


def page_texts(page: str) -> Iterator[str]:
    """Every text of a page that may hold personal data."""
    data = _json(page)
    return _html_texts(_unstream(page)) if data is None else _json_texts(data)


def _html_texts(html: str) -> Iterator[str]:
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
