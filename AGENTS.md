# AGENTS.md

Guidance for coding agents working in this repository. `CLAUDE.md` is a symlink to this file.

## Rules

Read [CONTRIBUTING.md](CONTRIBUTING.md) first. It applies to agents in full: setup and commands (`mise run lint`,
`mise run test`, a single test with `uv run pytest tests/<file>.py -k <name>`), tests and fixtures, coverage, the rules
for requests to Amazon and for personal data, documentation, and commit types. The points that matter most:

- Run `mise run hooks` before the first commit, and never bypass the git hooks with `--no-verify`.
- The client is strictly read-only: `GET` requests only, and only to URLs of the allow-list `READ_ONLY_URLS` in
  `amazon_products/pages.py`. Only add pages that are read. The one exception is the form that loads the next page of
  reviews, posted only to the URLs of `READ_ONLY_FORMS`; add no other form.
- Never commit, paste or attach real pages. Only fixtures made with `scripts/extract_fixtures.py` go in
  `tests/fixtures/<tld>/`.
- Keep the documentation in step with the code, see [Documentation](#documentation).

On top of that:

- Never run the CLI against Amazon unless you are asked to. Tests and checks run offline.
- Never try to solve or get around Amazon's bot protection (the AWS WAF challenge) or a captcha. The client reports
  them as errors; a signed-in session is the way through.
- mypy is strict and covers only `amazon_products/`. ruff's line length is 119.

## Documentation

- When a change touches what the docs describe, update every document that describes it in the same change:
  `README.md`, `SECURITY.md`, `DOCKERHUB.md`, `CONTRIBUTING.md` and `docker-mcp.yml` (see CONTRIBUTING.md).
  `README.md` covers every change to the CLI, the JSON output, the MCP tools and the library API.
- `DOCKERHUB.md` is the page on Docker Hub, set by the publish workflow with each newest release. Keep its quick start,
  commands, variables, MCP tools and tags in step with the README. Docker Hub takes at most 25,000 bytes, and every
  link must be an absolute URL.

## Architecture

The package searches Amazon (pages in English, or with `--language native` in German on amazon.de) and outputs the results and the filters of the results page, the
details of products, their reviews, all offers of a product and the profiles of sellers, as JSON or text, on the
command line or as the tools of an MCP server. Login and the session come from the `amazon-auth` dependency.

- `cli.py`: click group, entry point `amazon-products`. `login`, `logout` and `check-session` are amazon-auth's
  commands, re-exported. `search`, `filters`, `product`, `reviews`, `offers` and `seller` build a `ProductsClient`. `_Group` turns the errors into messages
  with hints (sign in, wait). `mcp` starts the MCP server with the options of the group.
- `options.py`: what the CLI and the MCP server share: the choices of the options, the `SearchQuery` and the filters
  of offers and reviews from the options (`build_query`, `offer_filters`, `review_filters`), the error messages with
  their hints (`error_message`) and the lines of a partial result (`partial_messages`).
- `mcp_server.py`: the MCP server (`mcp` SDK, stdio). One tool per command but `logout`, with the options as
  parameters and `response_format` (`json` as `--json`, `text` as the CLI); `search`, `filters` and `reviews` take
  `**options` and declare their parameters with `_options`. The client is synchronous, so each call
  runs in a thread, one at a time. stdout carries the protocol: amazon-auth writes to stderr (`StderrIO`), and its
  prompts fail in every tool but `login`.
- `mcp_sign_in.py`: the `login` tool (`SignIns`). It signs in with Playwright if it can open a window, otherwise with
  the credentials of the environment in a thread (`SignIn`) whose questions go to the user as elicitations: during the
  call on older protocol versions, as an `InputRequiredResult` from 2026-07-28 on.
- `pages.py` → `PageLoader`: all HTTP. It checks every URL and redirect against the read-only allow-list (`post`
  against `READ_ONLY_FORMS`, without following redirects), waits `delay` (plus up to
  half of it at random) between requests, sends the headers of a navigation within the site, detects the bot
  protection (WAF challenge with status 202, block page with 503), missing pages (404) and sign-in redirects, retries
  a page once (`load_page`, `load_form`, `load_data`) and saves failed and debug pages.
- `client.py` → `ProductsClient`. `search()` resolves the named filters of the `SearchQuery` (`_refinements`: up to
  `MAX_RESOLVE_ROUNDS` loads of the first results page, a brand falls back to `p_89:<name>`, and then all brands do),
  then loads the pages. Only a failure of the first page is fatal. `product()` takes an ASIN or a product URL of the
  session's site (`asin_of`) and always loads `/dp/<ASIN>`. `offers()` loads the pages of all offers
  (`/gp/product/ajax/aodAjaxMain?asin=…&pageno=N`, filters as compact JSON in `filters`) until the page limit, an
  empty page or the stated total; the total leaves out the featured offer, which is dropped when filters are set.
  `seller()` takes a seller ID or a URL of the site with `seller=` (`seller_id_of`) and loads `/sp?seller=<ID>`.
  `reviews()` loads `/product-reviews/<ASIN>` with the filters as query parameters, then (`review_pages.py`) each next
  page as its button does: a `POST` of the form of `review_query.py` to the path in the page's settings (`#cr-state-object`) with its
  CSRF token. The answer is a stream of JSON updates separated by `&&&`; reviews seen before are dropped.
  Some sites, amazon.es among them, serve a page that builds its reviews from JSON (`script#arp-bootstrap`); its next
  page is JSON too, loaded with a `GET` of the path in that JSON (`load_data`).
- `review_query.py`: the URL of the first page of reviews and the URL and form of each next page, or the URL of its
  JSON.
- `query.py`: the search URL (`k`, `i`, `rh`, `s`, `page`), the fixed `rh` values (node, price, sellers, raw values)
  and the lookup of named filters in the filter groups of a page.
- `parse/`: pure functions from HTML to models, with no requests. All CSS selectors are in `parse/selectors.py`.
  `parse/product.py` (with `details.py` and `reviews.py`) reads texts as a screen reader does (`spoken_text_of`),
  which leaves out the doubled on-screen prices, popovers and hidden elements. `parse/reviews.py` also reads
  the page of all reviews and the stream of a later page, `parse/review_data.py` the page that builds its reviews
  from JSON and its later pages. `parse/offers.py` reads a page of offers, `parse/seller.py`
  a seller profile.
- `locales/`: texts and number formats of the English pages (`en.py`) and the German ones (`de.py`), both built on
  `base.py`, and the currency per site (`SITE_CURRENCIES`). One English locale serves every site with English pages.
  `get_locale(site, language)` picks the locale of a `Language`; `native_language_of` (`NATIVE_LOCALES`) gives the
  locale and cookie of a site's own language and refuses the sites whose language is not supported.
- `constants.py` → `NativeLanguageConstants`: amazon-auth constants that set the language cookie and `Accept-Language`
  of the site's own language. A session gets them with `constants_class` (`NATIVE_LANGUAGE_CONSTANTS`); the client
  reads its `language` from them. The CLI builds such a session only for its own commands, so `login`, `logout` and
  `check-session` keep English.
- `models.py` holds the dataclasses. `serialize.py` turns them into JSON (amounts as decimal strings). `text.py` does
  the plain-text output, `product_text.py` that of a product, `review_text.py` that of reviews,
  `seller_text.py` that of offers and sellers.

Error model: a failure of the first results page, an unresolved filter, the bot protection, a captcha and an expired
session are fatal (exit 1). A later results page, page of offers or page of reviews that fails twice, or does not
exist (404, not retried), ends the list with a `ParseError` in `parse_errors` (exit 2, partial result). A received page is saved to
`~/.cache/amazon-products/failed/`. For `product` and `seller`, any failure of the page is fatal, and a
missing product or seller raises `NotFoundError`. `reviews` without a signed-in session raises `SessionExpiredError`.
