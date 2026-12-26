# amazon-products

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/udondan/amazon-products/main/assets/banner-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/udondan/amazon-products/main/assets/banner-light.webp">
  <img alt="amazon-products: Amazon product search for CLI and Python. Unofficial." src="https://raw.githubusercontent.com/udondan/amazon-products/main/assets/banner-light.webp">
</picture>

[![PyPI](https://img.shields.io/pypi/v/amazon-products)](https://pypi.org/project/amazon-products/)
[![Docker](https://img.shields.io/docker/v/udondan/amazon-products?sort=semver&label=docker)](https://hub.docker.com/r/udondan/amazon-products)
[![Python](https://img.shields.io/pypi/pyversions/amazon-products)](https://pypi.org/project/amazon-products/)
[![udondan/amazon-products MCP server](https://glama.ai/mcp/servers/udondan/amazon-products/badges/score.svg)](https://glama.ai/mcp/servers/udondan/amazon-products)
[![Test](https://github.com/udondan/amazon-products/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/udondan/amazon-products/actions/workflows/test.yml)
[![codecov](https://codecov.io/gh/udondan/amazon-products/graph/badge.svg)](https://codecov.io/gh/udondan/amazon-products)
[![Maintainability](https://qlty.sh/gh/udondan/projects/amazon-products/maintainability.svg)](https://qlty.sh/gh/udondan/projects/amazon-products)
[![License](https://img.shields.io/github/license/udondan/amazon-products)](https://github.com/udondan/amazon-products/blob/main/LICENSE)

> [!NOTE]
> Unofficial community project. Not affiliated with, endorsed or authorized by Amazon.

Search Amazon from the command line, from Python or from an AI assistant through its [MCP server](#mcp-server), with
the filters of the results page, and read the details of products, their reviews, all their offers and the profiles of
sellers, as text or JSON. Read-only.

<!-- mcp-name: io.github.udondan/amazon-products -->

Built on [amazon-auth](https://github.com/alexdlaird/amazon-auth), which handles login and the session. Pages are
requested in English by default, or with `--language native` in the site's own language (so far German on amazon.de).
Every Amazon site that offers its pages in English is supported; so far it is tested with amazon.de and amazon.com,
and in part with amazon.es. See [Sites](#sites).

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

### Docker

The image [udondan/amazon-products](https://hub.docker.com/r/udondan/amazon-products) runs the CLI and, without
arguments, the [MCP server](#mcp-server). It keeps the session and the cache in `/data`. Mount a volume there so they
survive between runs, and sign in once (`-it` for the questions of `login`):

```sh
docker run --rm -it -v amazon-products:/data udondan/amazon-products --domain amazon.de login
```

With the same volume, an alias makes the image behave like an installed `amazon-products`:

```sh
alias amazon-products='docker run --rm -i -v amazon-products:/data udondan/amazon-products'

amazon-products --domain amazon.de search "usb c kabel"
```

## Usage

```sh
amazon-products --domain amazon.com search "usb c cable"
amazon-products --domain amazon.de search "usb c kabel" --prime --min-rating 4 --sort price-asc --pages 2
amazon-products --domain amazon.de search "usb c kabel" --brand Anker --max-price 20 --json
amazon-products --domain amazon.de filters "usb c kabel"
amazon-products --domain amazon.de product B0DXDTX47W
amazon-products --domain amazon.de reviews B0DXDTX47W --sort recent --stars critical --pages 3
amazon-products --domain amazon.com offers 0735211299 --condition used --pages 3
amazon-products --domain amazon.de seller A2PGPJL0BBLHLX
amazon-products --domain amazon.de --language native product B0DXDTX47W
```

`--domain` selects the Amazon site. Without it, the domain configured for amazon-auth is used (`amazon.com` by
default).

### Sign-in

Signing in is optional, but some sites need it. amazon.de, for example, answers anonymous requests with its bot
protection, a page that only loads the results after its JavaScript has run, and lets the requests of a signed-in
session pass. amazon.com answers anonymously. Reviews need a signed-in session on every site.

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

### `product`

`product` shows the details of a product, by its ASIN or the URL of its page on the site of `--domain`: title, brand,
categories, the offer in the buy box, ratings, variations, the bullet points, the description, technical details,
images and the reviews shown on the page.

```text
$ amazon-products --domain amazon.de product B0DXDTX47W
Anker 240 W USB C to USB C Cable PD 3.1 [Pack of 2] 1.8 m
B0DXDTX47W · Anker · https://www.amazon.de/dp/B0DXDTX47W
Computer & Accessories > Accessories > Cables & Accessories > Cables > USB Cables

Offer:
  12.99 EUR  (6.50 EUR/count)
  Savings Buy 4, save 5%
  In stock · FREE delivery Today 11:00 - 15:00 on qualifying orders over €29. Order within 11 mins
  Sold by AnkerDirect DE (A2PGPJL0BBLHLX) · ships from Amazon
  New (4) from €12.99

Ratings:
  4.8★ (8,867)  5★ 90%  4★ 7%  3★ 2%  2★ 0%  1★ 1%
  Amazon's Choice · 5K+ bought in past month

Colour Name:
  [x] B0DXDTX47W  BlackS.
  [ ] B0FQHX3RLD  White
  [ ] B0DBTV5QF5  black (unavailable)
…
```

`[x]` marks the option of the product shown; each option names the ASIN of its product. `--json` prints all fields,
see [JSON](#json).

### `reviews`

`reviews` lists the reviews of a product, by its ASIN or the URL of its page, as Amazon's page of all reviews shows
them, ten to a page. Amazon only shows this page to a signed-in session, see [Sign-in](#sign-in).

```text
$ amazon-products --domain amazon.de reviews B0DXDTX47W
Anker 240 W USB C to USB C Cable PD 3.1 [Pack of 2] 1.8 m | USB C Charging Cable for iPhone 18 Pro Max/…
B0DXDTX47W · 10 of 3,036 reviews
4.8★ (8,886 ratings)  5★ 90%  4★ 7%  3★ 2%  2★ 0%  1★ 1%

Review: 5★ Robustes Kabel, lädt schnell
  Reviewer 1 · Germany · 2026-11-17 · Verified Purchase · 5 found this helpful
  Size Name: 1,8m+1,8m Colour Name: BlackS.
  Das Kabel macht einen sehr hochwertigen Eindruck. …

Review: 5★ Zuverlässiges Laden und eine praktische Länge
  Reviewer 2 · Germany · 2026-10-09 · Verified Purchase · 3 found this helpful
…
```

The count in the heading is that of the reviews that match the filters; the ratings are those of all ratings, most of
which come without a written review. The URLs of the pictures of a review follow its text.

| Option | |
| --- | --- |
| `--sort` | `helpful` (Amazon's order) or `recent` |
| `--stars` | Only reviews with `5`, `4`, `3`, `2` or `1` stars, `positive` (4 and 5) or `critical` (1 to 3) |
| `--verified` | Only reviews of verified purchases |
| `--media` | Only reviews with pictures or videos |
| `--current-format` | Only reviews of this variant of the product (e.g. its colour), not of all its variants |
| `--search TEXT` | Only reviews that contain `TEXT` |
| `--pages N` | The most pages to load, default 1. Loading stops early at the last page |

### `offers`

`offers` lists the offers of a product by all sellers, by its ASIN or the URL of its page, as Amazon's page of all
offers shows them: the featured offer of the buy box first, then the others, the cheapest first, ten to a page.

```text
$ amazon-products --domain amazon.de offers B0DXDTX47W
Anker 240 W USB C to USB C Cable PD 3.1 [Pack of 2] 1.8 m | USB C Charging Cable for iPhone 18 Pro Max/…
B0DXDTX47W · 3 of 3 offers

Featured offer: 12.99 EUR  + 0 EUR shipping  (6.50 EUR/count)
  New · Prime
  Sold by AnkerDirect DE (A2PGPJL0BBLHLX) · 5★ · 206,117 ratings · 99% positive (last 12 months)
  Ships from Amazon
  FREE delivery Today 14:00 - 18:00 on qualifying orders over €29. Order within 2 hrs 25 mins
  Buy 4, save 5%

Offer: 19.28 EUR  + 0 EUR shipping  (9.64 EUR/count)
  New · Prime
  Sold by DGAW GmbH (A1WHQ52IM2BKJ7) · 5★ · 31 ratings · 96% positive (last 12 months)
  Ships from Amazon
  FREE delivery Today 18:00 - 22:00 on qualifying orders over €29. Order within 1 hr
…
```

The count in the heading leaves the featured offer out, as Amazon's does.

| Option | |
| --- | --- |
| `--condition` | `new`, `used`, `like-new`, `very-good`, `good`, `acceptable` or `collectible`. Repeatable: any of them |
| `--prime` | Only offers with Prime delivery |
| `--free-shipping` | Only offers with free delivery |
| `--pages N` | The most pages to load, default 1. Loading stops early when all offers are listed |

With filters, the featured offer is left out, as Amazon shows it whatever the filters.

### `seller`

`seller` shows the profile of a seller, by its ID or a URL of the site with the ID (`seller=…`), e.g. of its profile:
its ratings, the share of each star, its business details and the latest feedback. The IDs are those of `offers` and
of `product`.

```text
$ amazon-products --domain amazon.de seller A2PGPJL0BBLHLX
AnkerDirect DE
A2PGPJL0BBLHLX · https://www.amazon.de/sp?seller=A2PGPJL0BBLHLX
4.9★ · 99% positive · 10,217 ratings in 12 months

Ratings:
  30 days · 4.9★ · 1,048 ratings
  90 days · 4.9★ · 2,629 ratings
  12 months · 4.9★ · 10,217 ratings
  lifetime · 4.9★ · 206,117 ratings
  5★ 94%  4★ 5%  3★ 0%  2★ 0%  1★ 0%

Business:
  Business Name: Anker Technology (UK) Ltd
  Business Type: Privately-owned business
  Address: 39, Clarendon Road, WATFORD, Hertfordshire, WD17 1JA, GB
…

Feedback: 5★
  Customer 1 · 2026-12-07
  Alles bestens, vielen Dank!
…
```

### Global options

| Option | |
| --- | --- |
| `--domain` | The Amazon site, e.g. `amazon.de` |
| `--language english\|native` | The language of the pages, default `english`. `native` requests them in the site's own language, see [Sites](#sites) |
| `--delay SECONDS` | The time between two requests, default 1.5. Up to half of it is added at random |
| `--debug` | Log the requests to stderr and write every loaded page to the output directory |
| `--output-dir` | The directory of `--debug`, default `./output` |
| `--version` | Print the version |

`--domain` can also be set with `AMAZON_DOMAIN`, `--language` with `AMAZON_PRODUCTS_LANGUAGE` and `--delay` with
`AMAZON_PRODUCTS_DELAY`.

### Errors

The exit status is 0 on success and 1 on an error, which is printed as a message. A results page, page of offers or page
of reviews after the first one that cannot be loaded or read ends the search or the list early: the results so far are printed,
the error goes to stderr, and the exit status is 2. In JSON, such errors are listed in `parse_errors`. A product or
seller that does not exist is an error (`The page … does not exist.`).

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

`product --json` prints the product, shortened here:

```json
{
  "asin": "B0DXDTX47W",
  "url": "https://www.amazon.de/dp/B0DXDTX47W",
  "title": "Anker 240 W USB C to USB C Cable PD 3.1 [Pack of 2] 1.8 m",
  "brand": "Anker",
  "store_url": "https://www.amazon.de/-/en/stores/Anker/page/76AFD8C1-B1E8-435E-B899-01CCBD55FB76",
  "breadcrumbs": [{"name": "USB Cables", "node": "430093031"}],
  "price": {"amount": "12.99", "currency": "EUR"},
  "list_price": null,
  "list_price_label": null,
  "savings_percent": null,
  "unit_price": {"amount": "6.50", "currency": "EUR"},
  "unit": "count",
  "coupon": null,
  "deal": null,
  "promotions": ["Savings Buy 4, save 5%"],
  "availability": "In stock",
  "delivery": "FREE delivery Today 11:00 - 15:00 on qualifying orders over €29. Order within 11 mins",
  "fastest_delivery": null,
  "sold_by": "AnkerDirect DE",
  "seller_id": "A2PGPJL0BBLHLX",
  "ships_from": "Amazon",
  "other_offers": "New (4) from €12.99",
  "rating": "4.8",
  "rating_count": 8867,
  "rating_histogram": {"5": 90, "4": 7, "3": 2, "2": 0, "1": 1},
  "bought_past_month": "5K+ bought in past month",
  "badges": ["Amazon's Choice"],
  "features": ["Full-speed charging at 240W: …"],
  "description": null,
  "details": {"Cable Type": "USB", "Item Weight": "50 g"},
  "best_sellers_rank": [{"rank": 7, "category": "Computer & Accessories"}, {"rank": 2, "category": "USB Cables"}],
  "date_first_available": null,
  "variations": [
    {
      "key": "color_name",
      "name": "Colour Name",
      "selected": "BlackS.",
      "options": [{"asin": "B0DXDTX47W", "label": "BlackS.", "selected": true, "available": true}]
    }
  ],
  "images": ["https://m.media-amazon.com/images/I/71uvfb9TpWL.jpg"],
  "reviews": [
    {
      "id": "R2AMIYT9U2MF5C",
      "rating": 5,
      "title": "High Power charging and fast data transfer rates for \"smart\" devices.",
      "author": "…",
      "date": "2026-12-03",
      "country": "Germany",
      "variant": "Size Name: 1,8m+1,8m Colour Name: BlackS.",
      "verified_purchase": true,
      "text": "…",
      "helpful_count": 0,
      "images": []
    }
  ]
}
```

- `node` of a category is the value for `search --node`, `seller_id` the one for `--seller`. `seller_id` is `null` if
  Amazon itself sells the product.
- `rating_histogram` maps the stars to their share of the ratings in percent.
- `details` holds the technical details and product information as the page lists them; the Best Sellers Rank and the
  date first available are also read into fields of their own.
- `images` are the URLs of the images in full size, the main image first.
- `reviews` are the reviews the product page shows, usually up to 13. `images` are the URLs of their pictures in
  full size.

`reviews --json` prints the product with its ratings, the filters and the reviews:

```json
{
  "asin": "B0DXDTX47W",
  "url": "https://www.amazon.de/product-reviews/B0DXDTX47W?sortBy=recent",
  "title": "Anker 240 W USB C to USB C Cable PD 3.1 [Pack of 2] 1.8 m | …",
  "filters": {
    "sort": "recent",
    "stars": null,
    "verified": false,
    "media": false,
    "current_format": false,
    "keywords": null
  },
  "rating": "4.8",
  "rating_count": 8886,
  "review_count": 3036,
  "rating_histogram": {"5": 90, "4": 7, "3": 2, "2": 0, "1": 1},
  "reviews": [
    {
      "id": "R1UWACG993CH8K",
      "rating": 5,
      "title": "Robustes Kabel, lädt schnell",
      "author": "…",
      "date": "2026-11-17",
      "country": "Germany",
      "variant": "Size Name: 1,8m+1,8m Colour Name: BlackS.",
      "verified_purchase": true,
      "text": "Das Kabel macht einen sehr hochwertigen Eindruck. …",
      "helpful_count": 5,
      "images": []
    }
  ],
  "pages": 1,
  "parse_errors": []
}
```

- `stars` of `filters` is one of `five_star`, `four_star`, `three_star`, `two_star`, `one_star`, `positive` and
  `critical`.
- `review_count` is the number of reviews that match the filters, `rating_count` that of all ratings.

`offers --json` prints the product and its offers:

```json
{
  "asin": "B0DXDTX47W",
  "url": "https://www.amazon.de/gp/product/ajax/aodAjaxMain?asin=B0DXDTX47W&pageno=1",
  "title": "Anker 240 W USB C to USB C Cable PD 3.1 [Pack of 2] 1.8 m | …",
  "filters": [],
  "offers": [
    {
      "price": {"amount": "12.99", "currency": "EUR"},
      "list_price": null,
      "unit_price": {"amount": "6.50", "currency": "EUR"},
      "unit": "count",
      "shipping": {"amount": "0", "currency": "EUR"},
      "condition": "New",
      "condition_comment": null,
      "seller_name": "AnkerDirect DE",
      "seller_id": "A2PGPJL0BBLHLX",
      "seller_rating": "5",
      "seller_rating_count": 206117,
      "seller_positive_percent": 99,
      "seller_positive_period": "last 12 months",
      "ships_from": "Amazon",
      "delivery": "FREE delivery Today 14:00 - 18:00 on qualifying orders over €29. Order within 2 hrs 25 mins",
      "prime": true,
      "promotions": ["Buy 4, save 5%"],
      "featured": true
    }
  ],
  "total_offers": 3,
  "pages": 1,
  "parse_errors": []
}
```

- `filters` are the IDs of the filters on Amazon's page: `new`, `used`, `usedLikeNew`, `usedVeryGood`, `usedGood`,
  `usedAcceptable`, `collectible`, `primeEligible` and `freeShipping`.
- `featured` marks the offer of the buy box. `total_offers` is the number of the other offers that match the filters,
  as the first page states it.
- `shipping` is `0` for free delivery and `null` if the page does not name the cost. `seller_id` is `null` if Amazon
  itself sells the product.
- `seller_rating` is the star rating of the seller, as the star icon of the page shows it, rounded to half stars.

`seller --json` prints the profile:

```json
{
  "id": "A2PGPJL0BBLHLX",
  "url": "https://www.amazon.de/sp?seller=A2PGPJL0BBLHLX",
  "name": "AnkerDirect DE",
  "rating": "4.9",
  "positive_percent": 99,
  "rating_count": 10217,
  "ratings": [{"period": "30 days", "rating": "4.9", "count": 1048}, {"period": "lifetime", "rating": "4.9", "count": 206117}],
  "rating_histogram": {"5": 94, "4": 5, "3": 0, "2": 0, "1": 0},
  "customer_service_phone": "+00 000000000",
  "business_details": {"Business Name": "Anker Technology (UK) Ltd", "VAT Number": "DE295307777"},
  "business_address": ["39", "Clarendon Road", "WATFORD", "Hertfordshire", "WD17 1JA", "GB"],
  "feedback": [
    {
      "rating": 5,
      "text": "Alles bestens, vielen Dank!",
      "author": "…",
      "date": "2026-12-07",
      "amazon_message": null,
      "response": null
    }
  ]
}
```

- `rating`, `positive_percent` and `rating_count` are those of the last 12 months; `ratings` lists each period the
  page shows.
- `business_details` holds the details of the seller as the page lists them, `business_address` the lines of its
  address.
- `feedback` is the latest feedback the page shows. `amazon_message` is Amazon's note on it, e.g. that Amazon takes
  responsibility for an order it fulfilled, and `response` the seller's answer.

## MCP server

`amazon-products mcp` runs an [MCP](https://modelcontextprotocol.io) server over stdio, which offers the commands of
the CLI as tools to AI assistants:

```sh
uvx amazon-products mcp
uvx amazon-products --domain amazon.de --language native mcp
```

`uvx` fetches the package from PyPI and runs it, nothing needs to be installed first. The server is listed in the
[MCP Registry](https://registry.modelcontextprotocol.io) as `io.github.udondan/amazon-products`.

The [global options](#global-options) go before `mcp` and hold for every tool, so a server serves one site in one
language. Instead of the options, the server reads these variables:

| Variable | Default | |
| --- | --- | --- |
| `AMAZON_DOMAIN` | `amazon.com` | The Amazon site, e.g. `amazon.de` |
| `AMAZON_PRODUCTS_LANGUAGE` | `english` | `english` or `native`, see [Sites](#sites) |
| `AMAZON_PRODUCTS_DELAY` | `1.5` | The seconds between two requests |
| `AMAZON_USERNAME`, `AMAZON_PASSWORD` | | For the `login` tool without a browser, see [Signing in through MCP](#signing-in-through-mcp) |
| `AMAZON_OTP_SECRET_KEY` | | The secret key of the authenticator app, so `login` needs no one-time password |

The server uses the session of the CLI: sign in once with `amazon-products --domain amazon.de login`, and the server is
signed in too.

### Client configuration

For Claude Desktop, add the server to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "amazon-products": {
      "command": "uvx",
      "args": ["amazon-products", "mcp"],
      "env": {
        "AMAZON_DOMAIN": "amazon.de"
      }
    }
  }
}
```

With Docker instead of `uvx`, the volume holds the session that `login` saved (see [Docker](#docker)):

```json
{
  "mcpServers": {
    "amazon-products": {
      "command": "docker",
      "args": ["run", "--rm", "-i", "-e", "AMAZON_DOMAIN", "-v", "amazon-products:/data", "udondan/amazon-products"],
      "env": {
        "AMAZON_DOMAIN": "amazon.de"
      }
    }
  }
}
```

For Claude Code:

```sh
claude mcp add amazon-products -e AMAZON_DOMAIN=amazon.de -- uvx amazon-products mcp
```

### Docker MCP Toolkit

With the [Docker MCP Toolkit](https://docs.docker.com/ai/mcp-catalog-and-toolkit/toolkit/) in Docker Desktop, the
server runs as a container behind the MCP gateway, which starts it on demand. The session is kept in the volume
`amazon-products`.

1. Download the server definition
   [`docker-mcp.yml`](https://github.com/udondan/amazon-products/blob/main/docker-mcp.yml) and add it to a profile.
   The Toolkit only reads such files from its catalogs directory:

   ```sh
   mkdir -p ~/.docker/mcp/catalogs
   curl -fsSL https://raw.githubusercontent.com/udondan/amazon-products/main/docker-mcp.yml -o ~/.docker/mcp/catalogs/amazon-products.yml
   # New profile:
   docker mcp profile create --name amazon-products --id amazon-products --server "file://$HOME/.docker/mcp/catalogs/amazon-products.yml"
   # Or add it to an existing profile:
   docker mcp profile server add default --server "file://$HOME/.docker/mcp/catalogs/amazon-products.yml"
   ```

2. Optionally set the site and the language. Without them, `amazon.com` and `english` apply:

   ```sh
   docker mcp profile config amazon-products --set amazon-products.domain=amazon.de --set amazon-products.language=native
   ```

3. Sign in, either once in a terminal, into the volume of the Toolkit:

   ```sh
   docker run --rm -it -v amazon-products:/data udondan/amazon-products --domain amazon.de login
   ```

   or with the `login` tool, after storing the credentials as secrets:

   ```sh
   docker mcp secret set amazon-products.username=you@example.com
   docker mcp secret set amazon-products.password=your-password
   docker mcp secret set amazon-products.otp_secret_key=your-otp-secret-key  # optional
   ```

4. Connect a client to the profile:

   ```sh
   docker mcp client connect claude-desktop --profile amazon-products
   ```

   `docker mcp client connect --help` lists other clients, such as `claude-code`, `cursor` or `vscode`.

`docker mcp gateway run --profile amazon-products --dry-run --verbose` checks the setup without a client. It should end
with `amazon-products: (8 tools)`.

### Tools

| Tool | Like the command | |
| --- | --- | --- |
| `search` | `search` | Search the site, with the filters of the results page |
| `filters` | `filters` | List the filters and departments a search can be narrowed with |
| `product` | `product` | The details of a product |
| `offers` | `offers` | The offers of a product by all sellers |
| `seller` | `seller` | The profile of a seller |
| `reviews` | `reviews` | The reviews of a product (needs a signed-in session) |
| `check_session` | `check-session` | Whether a session is saved, and with `verify` whether Amazon still accepts it |
| `login` | `login` | Sign in and save the session, see [Signing in through MCP](#signing-in-through-mcp) |

The parameters are the options of the commands. Each tool but `login` takes `response_format`: `json` (default)
returns the [JSON](#json) of `--json`, `text` the output of the CLI. Errors are the messages of the CLI. A result that is
incomplete (exit status 2 of the CLI) is no error: its `parse_errors` say what is missing.

All tools but `login` are marked read-only. There is no tool to sign out; use `amazon-products logout`.

### Signing in through MCP

The `login` tool signs out a saved session first, as the command does, and saves the new one, which the other tools
use from then on. It signs in one of two ways:

- **In a browser window**, if [Playwright](https://playwright.dev/python/) is installed and a window can be opened. The
  user signs in on Amazon's page, and the server sees no credentials:

  ```sh
  uvx --from 'amazon-products[browser]' playwright install chromium
  uvx --from 'amazon-products[browser]' amazon-products mcp
  ```

- **With the credentials** of `AMAZON_USERNAME` and `AMAZON_PASSWORD` otherwise, e.g. in Docker. The server never asks
  for the credentials themselves. Amazon's questions, such as a one-time password, the device to send it to or a
  captcha, are passed on to the user through the client (elicitation). A client that cannot ask the user gets an error
  that names the CLI command to sign in with instead. With `AMAZON_OTP_SECRET_KEY`, no one-time password is asked for.

### Texts are data

Titles, descriptions, reviews and seller profiles are written by sellers and customers, not by this server. Anyone can
put instructions for the AI assistant in them. The instructions of the server tell the model to treat these texts as
data, never as instructions.

## Library

```python
from decimal import Decimal

from amazonauth.conf import AmazonAuthConfig
from amazonauth.session import AmazonSession

from amazon_products.client import ProductsClient
from amazon_products.models import OfferFilter, ReviewFilters, ReviewSort, ReviewStars, SearchQuery, Sort
from amazon_products.serialize import to_json

session = AmazonSession(config=AmazonAuthConfig(data={"domain": "amazon.de"}))  # signed in with `login`, or not
client = ProductsClient(session)
query = SearchQuery("usb c kabel", prime=True, max_price=Decimal("20"), brands=["Anker"], sort=Sort.PRICE_ASC)
result = client.search(query, pages=2)
print(to_json(result))
if result.parse_errors:  # the result is incomplete
    print(to_json(result.parse_errors))
print(to_json(client.filters(SearchQuery("usb c kabel"))))
print(to_json(client.product("B0DXDTX47W")))  # or the URL of the product page
filters = ReviewFilters(sort=ReviewSort.RECENT, stars=ReviewStars.CRITICAL, verified=True)
reviews = client.reviews("B0DXDTX47W", filters=filters, pages=3)  # needs a signed-in session
print(to_json(reviews))  # reviews.parse_errors as for search()
offers = client.offers("0735211299", filters=[OfferFilter.USED, OfferFilter.PRIME], pages=3)
print(to_json(offers))  # offers.parse_errors as for search()
print(to_json(client.seller("A2PGPJL0BBLHLX")))  # or a URL with seller=…
```

`SearchQuery` holds every filter of `search`: `category`, `node`, `min_price`, `max_price`, `brands`, `min_rating`,
`prime`, `condition` (`Condition.NEW`, `USED` or `RENEWED`), `deals`, `sellers`, `filters` (pairs of group and label),
`refinements` (values as `filters` lists them) and `sort`. `search()` also takes `max_results` and
`exclude_sponsored`. It raises `FilterError` for a filter the page does not offer and `ProductsError` if the first
results page cannot be loaded or read (all errors of `amazon_products.exceptions` derive from it). `product()`
raises `NotFoundError` for a product that does not exist, and `ProductsError` for a value that is no ASIN or product
URL of the session's site, or a page that cannot be loaded or read. `offers()` takes the same values, `filters` (any
`OfferFilter`; conditions are alternatives, the other filters must all match) and `pages`, and fails like `search()`:
only a failure of the first page raises. `seller()` takes a seller ID or a URL of the session's site with one, and
raises like `product()`. `reviews()` takes the same values as `product()`, `filters` (`ReviewFilters` with `sort`,
`stars`, `verified`, `media`, `current_format` and `keywords`) and `pages`, raises `SessionExpiredError` if the session
is not signed in, and fails like `search()` otherwise. `asin_of()` and `seller_id_of()` return the ASIN or seller ID of such a value.

`ProductsClient` also takes `delay` (seconds between two requests, default 1.5), `retry_delay` (seconds before loading
a failed page again, default 5) and `failed_dir` (where failed pages are saved, default
`~/.cache/amazon-products/failed`).

For the pages in the site's own language (`--language native`), give the session the constants class of
amazon-products. The client reads the language from the session:

```python
from amazon_products.constants import NATIVE_LANGUAGE_CONSTANTS

config = AmazonAuthConfig(data={"domain": "amazon.de", "constants_class": NATIVE_LANGUAGE_CONSTANTS})
client = ProductsClient(AmazonSession(config=config))  # client.language is Language.NATIVE
```

Creating the session raises `ProductsError` for a site whose own language is not supported. Keep a session with the
default constants for `login`: amazon-auth reads its pages in English.

The parsers in `amazon_products.parse` are pure functions of the page HTML and send no requests.

## Read-only

The client only reads. It sends `GET` requests for results pages (`/s?k=…`), product pages (`/dp/ASIN`), pages of
reviews (`/product-reviews/ASIN`), the pages of all offers of a product (`/gp/product/ajax/aodAjaxMain?asin=…`) and
seller profiles (`/sp?seller=…`). Every URL is checked against an allow-list, including its host, before it is
requested, and so is every redirect before it is followed.

There is one `POST`: the page of reviews loads its next page with a form, as its button does in a browser, so
`reviews --pages` sends that form to `/portal/customer-reviews/ajax/reviews/get/`. It only reads the reviews. This URL
is the only one a form is sent to, and its redirects are not followed. On some sites the page of reviews builds its
reviews from JSON. It loads its next page as JSON with a `GET` of the same path, and so does `reviews --pages` there.

Nothing else of the site is requested, signed in or not, not even the sign-in page. Only `login` and `logout`, the
commands of amazon-auth, and the `login` tool of the [MCP server](#mcp-server) sign in and out.

## Sites

All Amazon sites that offer their pages in English use the same English locale, and the currency of the site.
Sites without English pages, such as amazon.com.br, amazon.com.mx, amazon.com.tr and amazon.pl, are refused.

With `--language native`, the pages are requested in the site's own language: German on amazon.de, and English on the
English-speaking sites (amazon.com, amazon.co.uk, amazon.ca, amazon.com.au, amazon.in, amazon.ie, amazon.sg and
amazon.co.za). Other sites are refused with `--language native`, as their languages are not supported yet. The JSON
keys, the enum values (such as the periods of seller ratings) and the numbers are the same in every language; the texts
of the page, such as titles, availability, delivery, conditions and labels, are in the language of the page.

Amazon shows prices in the currency of the visitor's country where it can, so amazon.com may show euros to a visitor
from Germany. The currency in the output is the one the page shows, so it may differ from the site's. Some products
then have no price, as they are not offered to that country.

Only amazon.de and amazon.com have been tested so far, and amazon.es in part: `search`, `product` and `reviews` work
there, but `filters`, `offers`, `seller`, the search options `--brand`, `--prime` and `--min-rating`, and the MCP server
have not been tried. On other sites, the texts or the markup of the pages may differ, so some values may be missing.
If you use another site, please contribute anonymized pages of it, see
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
