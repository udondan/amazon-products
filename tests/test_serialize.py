import datetime
import json
from decimal import Decimal

from amazon_products.models import Condition, Money, SearchQuery, Sort
from amazon_products.serialize import to_json, to_json_value


def test_to_json_value() -> None:
    query = SearchQuery("kabel", min_price=Decimal("5.50"), condition=Condition.NEW, filters=[("Brands", "Anker")])
    value = to_json_value(query)
    assert value["min_price"] == "5.50"
    assert value["condition"] == "new"
    assert value["filters"] == [["Brands", "Anker"]]
    assert value["sort"] is None
    assert to_json_value({1: Money(Decimal("1.0"), "EUR")}) == {"1": {"amount": "1.0", "currency": "EUR"}}
    assert to_json_value(datetime.date(2026, 12, 7)) == "2026-12-07"
    assert to_json_value(datetime.datetime(2026, 12, 7, 10, 30)) == "2026-12-07T10:30:00"
    assert to_json_value(Sort.RATING) == "review-rank"
    # A class is not a model
    assert to_json_value(Money) is Money


def test_to_json() -> None:
    assert to_json(Money(Decimal("2"), "EUR"), indent=None) == '{"amount": "2", "currency": "EUR"}'
    assert json.loads(to_json([SearchQuery("größe")]))[0]["keywords"] == "größe"
    assert "größe" in to_json(SearchQuery("größe"))
