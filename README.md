# amazon-products

[![PyPI](https://img.shields.io/pypi/v/amazon-products)](https://pypi.org/project/amazon-products/)
[![Python](https://img.shields.io/pypi/pyversions/amazon-products)](https://pypi.org/project/amazon-products/)
[![Test](https://github.com/udondan/amazon-products/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/udondan/amazon-products/actions/workflows/test.yml)
[![codecov](https://codecov.io/gh/udondan/amazon-products/graph/badge.svg)](https://codecov.io/gh/udondan/amazon-products)
[![Maintainability](https://qlty.sh/gh/udondan/projects/amazon-products/maintainability.svg)](https://qlty.sh/gh/udondan/projects/amazon-products)
[![License](https://img.shields.io/github/license/udondan/amazon-products)](https://github.com/udondan/amazon-products/blob/main/LICENSE)

> [!NOTE]
> Unofficial community project. Not affiliated with, endorsed or authorized by Amazon.

Search Amazon from the command line or from Python, with the filters of the results page, as text or JSON. Strictly
read-only.

Built on [amazon-auth](https://github.com/alexdlaird/amazon-auth), which handles login and the session, and requests
every page in English. Every Amazon site that offers its pages in English is supported; so far it is tested with
amazon.de and amazon.com. See [Sites](#sites).

## Installation

Requires Python 3.11.5 or later. Install the CLI from [PyPI](https://pypi.org/project/amazon-products/) with
[uv](https://docs.astral.sh/uv/):

```sh
uv tool install amazon-products
```

Or with [pipx](https://pipx.pypa.io/):

```sh
pipx install amazon-products
```

To use it as a [library](#library), add it to your project:

```sh
uv add amazon-products  # or: pip install amazon-products
```

Or from a checkout, prefixing the commands below with `uv run`:

```sh
uv sync
```

## Usage

```sh
amazon-products --domain amazon.com search "usb c cable"
amazon-products --domain amazon.de search "usb c kabel" --prime --min-rating 4 --sort price-asc --pages 2
amazon-products --domain amazon.de search "usb c kabel" --brand Anker --max-price 20 --json
amazon-products --domain amazon.de filters "usb c kabel"
```

`--domain` selects the Amazon site. Without it, the domain configured for amazon-auth is used (`amazon.com` by
default).

### Sign-in

Signing in is optional, but some sites need it. amazon.de, for example, answers anonymous requests with its bot
protection, a page that only loads the results after its JavaScript has run, and lets the requests of a signed-in
session pass. amazon.com answers anonymously.

```sh
amazon-products --domain amazon.de login           # asks for e-mail address, password and one-time password
amazon-products --domain amazon.de check-session
amazon-products --domain amazon.de logout
```

`login`, `logout` and `check-session` are the commands of amazon-auth. Each Amazon site has its own session, stored in
`~/.config/amazonorders/cookies.<site>.json` (e.g. `cookies.amazon.de.json`, for amazon.com `cookies.json`) and shared
with the other tools built on amazon-auth. Credentials are only asked for by `login` and never stored. When a session
is stored, every command uses it.

### `search`

| Option | Filters by |
| --- | --- |
| `--category ALIAS` | A department, by its alias, e.g. `computers` (`filters` lists them) |
| `--node ID` | A category, by its browse node ID |
| `--min-price`, `--max-price` | The price, in the currency of the site |
| `--brand NAME` | A brand. Repeatable: any of them |
| `--min-rating 1-4` | The average rating in stars, as far as the page offers it (usually 4 and up) |
| `--prime` | Prime delivery |
| `--condition new\|used\|renewed` | The condition |
| `--deals` | Deals and discounts |
| `--seller ID` | A seller, by its ID. Repeatable: any of them |
| `--filter GROUP=LABEL` | Any filter of the results page, by the title of its group and its label, e.g. `--filter "Length=1 to 1.49 m"`. Repeatable |
| `--refine KEY:VALUE` | A filter value as `filters` lists it, e.g. `p_123:3271`. Repeatable |

Filters of the same group are combined with "or", different groups with "and", as on the page.

`--prime`, `--min-rating`, `--condition`, `--deals`, `--brand` and `--filter` are offered by the results page with
IDs that differ by site and search. They are looked up in the filters of the first results page, which costs one more
request (two or three if a filter only shows up within a department chosen by another one). A filter the page does not
offer is an error that lists what the page offers instead. A brand the page does not list is searched by its name,
and so are the other brands of the search, so that any of them still matches.

| Option | |
| --- | --- |
| `--sort` | `relevance` (default), `price-asc`, `price-desc`, `rating`, `newest` or `bestsellers` |
| `--pages N` | The most results pages to load, default 1. A page has a few dozen results |
| `--max-results N` | The most results to show |
| `--exclude-sponsored` | Leave out sponsored results (ads) |
| `--json` | Print JSON, see [JSON](#json) |

```text
$ amazon-products --domain amazon.de search "usb c kabel"
  1. B0GX5WF5B9  10.98 EUR  RRP: 12.99 EUR  (2.75 EUR/count)  4.6★ (15,658)  Prime  Sponsored
     LISEN 240W USB C Kabel, PD 3.1 USB C Ladekabel, USB C auf USB C Kabel Set | 4 Stück/1M+1M+1.5M+1.5M | …
     Limited time deal · 3K+ bought in past month · Savings Buy 4, save 5% · FREE delivery Today 11:00 - 15:00 on €29 of qualifying items
…
  5. B0BR3L78XN  9.33 EUR  RRP: 10.99 EUR  (4.67 EUR/count)  4.7★ (20,380)  Prime
     INIU 240 W USB C Cable, [2 Pieces 2 m] PD Fast Charging Cable USB C to USBC | Nylon Braided PD Charging Cable …
     Best Seller in USB Cables · 5K+ bought in past month · … · More buying choices €9.14 (6+ used & new offers)
…
22 of over 20,000 results shown, from 1 page: https://www.amazon.de/s?k=usb+c+kabel
```

### `filters`

`filters` takes the keywords and filter options of `search` and lists the filters its results page offers, with the
value for `--refine`, and the departments for `--category`. `[x]` marks a filter that is applied.

```text
$ amazon-products --domain amazon.de filters "usb c kabel"
Delivery (p_85)
  [ ] All Prime  p_85:20943776031

Customer Review (p_72)
  [ ] 4 Stars & Up  p_72:419117031

Brands (p_123)
  [ ] Anker          p_123:3271
  [ ] UGREEN         p_123:48431
  [ ] Amazon Basics  p_123:234478
…
Departments (--category)
  aps                  All Departments
  alexa-skills         Alexa Skills
…
```

With `--json`, it also lists the sort orders the page offers.

### Global options

| Option | |
| --- | --- |
| `--domain` | The Amazon site, e.g. `amazon.de` |
| `--delay SECONDS` | The time between two requests, default 1.5. Up to half of it is added at random |
| `--debug` | Log the requests to stderr and write every loaded page to the output directory |
| `--output-dir` | The directory of `--debug`, default `./output` |

### Errors

The exit status is 0 on success and 1 on an error, which is printed as a message. A results page after the first one
that cannot be loaded or read ends the search early: the results so far are printed, the error goes to stderr, and the
exit status is 2. In JSON, such errors are listed in `parse_errors`.

A page that cannot be loaded or read is loaded once more, unless it does not exist. If it fails again, it is saved to
`~/.cache/amazon-products/failed` (or below `$XDG_CACHE_HOME`), so its structure can be analyzed, and the message names
the file. A captcha, the bot protection or an expired session is not retried: the message says what to do, for example
to sign in.

## JSON

`search --json` prints the search with its query, the results and the filters of the first page:

```json
{
  "query": {"keywords": "usb c kabel", "category": null, "…": "…"},
  "url": "https://www.amazon.de/s?k=usb+c+kabel",
  "items": [
    {
      "asin": "B0GX5WF5B9",
      "title": "LISEN 240W USB C Kabel, PD 3.1 USB C Ladekabel, …",
      "url": "https://www.amazon.de/dp/B0GX5WF5B9",
      "position": 1,
      "sponsored": true,
      "image_url": "https://m.media-amazon.com/images/I/81IAQ5MXGcL._AC_…_.jpg",
      "price": {"amount": "10.98", "currency": "EUR"},
      "list_price": {"amount": "12.99", "currency": "EUR"},
      "list_price_label": "RRP",
      "unit_price": {"amount": "2.75", "currency": "EUR"},
      "unit": "count",
      "rating": "4.6",
      "rating_count": 15658,
      "bought_past_month": "3K+ bought in past month",
      "prime": true,
      "badges": ["Limited time deal"],
      "coupon": null,
      "savings": "Savings Buy 4, save 5%",
      "delivery": "FREE delivery Today 11:00 - 15:00 on €29 of qualifying items",
      "other_offers": null
    }
  ],
  "total_results": 20000,
  "total_results_more": true,
  "pages": 1,
  "filters": [
    {"key": "p_123", "title": "Brands", "options": [{"label": "Anker", "value": "p_123:3271", "active": false}]}
  ],
  "parse_errors": []
}
```

- Amounts are decimal strings, in the currency the page shows (see [Sites](#sites)). Values the page does not show are
  `null`, e.g. the price of a product without offer.
- `position` counts the results of a page from 1, ads included.
- `list_price_label` is the label of the crossed-out price as the page shows it, e.g. `RRP`, `Was`, `List` or
  `Typical`.
- `total_results` is the number of results the page states; `total_results_more` is `true` if it states a lower bound
  ("over 20,000").
- `badges`, `bought_past_month`, `coupon`, `savings`, `delivery` and `other_offers` are the texts of the page.

`filters --json` prints `query`, `url`, `groups` (as `filters` above), `categories` (`alias` and `name`) and `sorts`
(the values of Amazon's `s` parameter).

## Library

```python
from decimal import Decimal

from amazonauth.conf import AmazonAuthConfig
from amazonauth.session import AmazonSession

from amazon_products.client import ProductsClient
from amazon_products.models import SearchQuery, Sort
from amazon_products.serialize import to_json

session = AmazonSession(config=AmazonAuthConfig(data={"domain": "amazon.de"}))  # signed in with `login`, or not
client = ProductsClient(session)
query = SearchQuery("usb c kabel", prime=True, max_price=Decimal("20"), brands=["Anker"], sort=Sort.PRICE_ASC)
result = client.search(query, pages=2)
print(to_json(result))
if result.parse_errors:  # the result is incomplete
    print(to_json(result.parse_errors))
print(to_json(client.filters(SearchQuery("usb c kabel"))))
```

`SearchQuery` holds every filter of `search`: `category`, `node`, `min_price`, `max_price`, `brands`, `min_rating`,
`prime`, `condition` (`Condition.NEW`, `USED` or `RENEWED`), `deals`, `sellers`, `filters` (pairs of group and label),
`refinements` (values as `filters` lists them) and `sort`. `search()` also takes `max_results` and
`exclude_sponsored`. It raises `FilterError` for a filter the page does not offer and `ProductsError` if the first
results page cannot be loaded or read (all errors of `amazon_products.exceptions` derive from it).

`ProductsClient` also takes `delay` (seconds between two requests, default 1.5), `retry_delay` (seconds before loading
a failed page again, default 5) and `failed_dir` (where failed pages are saved, default
`~/.cache/amazon-products/failed`).

The parsers in `amazon_products.parse` are pure functions of the page HTML and send no requests.

## Read-only

The client only sends `GET` requests, and only for results pages (`/s?k=…`). Every URL is checked against an
allow-list, including its host, before it is requested, and so is every redirect before it is followed. Nothing else
of the site is requested, signed in or not, not even the sign-in page.

## Sites

All Amazon sites that offer their pages in English use the same English locale, and the currency of the site.
Sites without English pages, such as amazon.com.br, amazon.com.mx, amazon.com.tr and amazon.pl, are refused.

Amazon shows prices in the currency of the visitor's country where it can, so amazon.com may show euros to a visitor
from Germany. The currency in the output is the one the page shows, so it may differ from the site's. Some products
then have no price, as they are not offered to that country.

Only amazon.de and amazon.com have been tested so far. On other sites, the texts or the markup of the pages may
differ, so some values may be missing. If you use another site, please contribute anonymized pages of it, see
[CONTRIBUTING.md](https://github.com/udondan/amazon-products/blob/main/CONTRIBUTING.md).

## Limitations

- The results and filters are those Amazon shows in a browser. Filters like `--min-rating` only offer what the page
  offers (usually 4 stars and up).
- Loading many pages quickly can make Amazon answer with a captcha or its bot protection. Keep `--pages` small, and the
  delay as it is.

## Development

See [CONTRIBUTING.md](https://github.com/udondan/amazon-products/blob/main/CONTRIBUTING.md) for setup, tests, the
rules for real pages and commits. To report a vulnerability, see
[SECURITY.md](https://github.com/udondan/amazon-products/blob/main/SECURITY.md).

## Disclaimer

This is an unofficial, independent open-source project and is not affiliated with Amazon.com, Inc. or its affiliates.
Amazon is a trademark of Amazon.com, Inc. or its affiliates. The name is used only to describe compatibility. This
tool reads Amazon's pages automatically, which Amazon's Conditions of Use may not permit. Use at your own risk and in
accordance with the Conditions of Use of your Amazon site.
