"""The text output of the commands, for people. Scripts use ``--json``."""

from amazon_products.models import (
    Money,
    SearchFilters,
    SearchResult,
    SearchResultItem,
)


def format_money(money: Money | None) -> str | None:
    return f"{money.amount} {money.currency}" if money is not None else None


def format_search_item(item: SearchResultItem, number: int) -> str:
    """A result in up to three lines: ASIN and figures, title, and the notes of the page."""
    figures = [item.asin]
    if (price := format_money(item.price)) is not None:
        figures.append(price)
    if (list_price := format_money(item.list_price)) is not None:
        figures.append(f"{item.list_price_label or 'List'}: {list_price}")
    if (unit_price := format_money(item.unit_price)) is not None:
        figures.append(f"({unit_price}/{item.unit})" if item.unit else f"({unit_price})")
    if item.rating is not None:
        count = f" ({item.rating_count:,})" if item.rating_count is not None else ""
        figures.append(f"{item.rating}★{count}")
    if item.prime:
        figures.append("Prime")
    if item.sponsored:
        figures.append("Sponsored")
    lines = [f"{number:>3}. {'  '.join(figures)}", f"     {item.title}"]
    notes = [*item.badges, item.bought_past_month, item.coupon, item.savings, item.delivery, item.other_offers]
    if notes := [note for note in notes if note]:
        lines.append(f"     {' · '.join(notes)}")
    return "\n".join(lines)


def format_search_result(result: SearchResult) -> str:
    lines = [format_search_item(item, number) for number, item in enumerate(result.items, 1)]
    shown = f"{len(result.items)} {'result' if len(result.items) == 1 else 'results'}"
    if result.total_results is not None:
        shown = (
            f"{len(result.items)} of {'over ' if result.total_results_more else ''}{result.total_results:,} results"
        )
    pages = "1 page" if result.pages == 1 else f"{result.pages} pages"
    lines.append(f"\n{shown} shown, from {pages}: {result.url}")
    return "\n".join(lines)


def format_filters(filters: SearchFilters) -> str:
    """The filter groups with their values for ``--refine``, then the departments."""
    lines = []
    for group in filters.groups:
        lines.append(f"{group.title} ({group.key})")
        width = max(len(option.label) for option in group.options)
        for option in group.options:
            lines.append(f"  [{'x' if option.active else ' '}] {option.label:<{width}}  {option.value}")
        lines.append("")
    if filters.categories:
        lines.append("Departments (--category)")
        width = max(len(category.alias) for category in filters.categories)
        lines.extend(f"  {category.alias:<{width}}  {category.name}" for category in filters.categories)
    return "\n".join(lines).rstrip()
