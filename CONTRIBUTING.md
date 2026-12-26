# Contributing

## Setup

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), which installs Python itself if needed.
[mise](https://mise.jdx.dev/) installs the versions of Python, uv and the linters that CI uses (`mise.toml`) and runs
the tasks below.

```sh
mise run install    # uv sync --locked
mise run lint       # ruff check, ruff format --check and mypy (strict)
mise run lint-fix   # ruff check --fix and ruff format
mise run test       # pytest
mise run lint-tools # the quality of the MCP tool descriptions (tdqs), writes the report tdqs.md
mise run server     # the MCP server over stdio
mise run inspect    # the MCP Inspector, connected to the server
mise run docker     # build the image and add it to the Docker MCP Toolkit profile amazon-products
```

Without mise, run the same commands with uv: `uv sync`, `uv run ruff check .`, `uv run ruff format --check .`,
`uv run mypy` and `uv run pytest`.

For the git hooks you also need [qlty](https://docs.qlty.sh/cli/quickstart), [jq](https://jqlang.org/download/) and
[Node.js](https://nodejs.org/en/download) (for `npx`). Install the hooks once per clone, before your first commit:

```sh
mise run hooks
```

It links every script of `.githooks` into the hooks directory of the repository, which all worktrees share, and
downloads markdownlint-cli2 into the npm cache, so the hook itself runs offline. The hooks run the checks of CI that
are fast and need neither network nor secrets, so findings show up before the pull request. Never skip them with
`--no-verify`. There is one hook, pre-commit:

- `mise run lint` (ruff check, ruff format --check and mypy), yamllint, markdownlint-cli2 in the version of the CI
  action, actionlint, and the syntax check of the JSON files.
- `qlty check --all` and the qlty smells that are new against `origin/main`, like CI.

It needs the virtual environment of `mise run install`. The tests, the build, the link check and CodeQL are left to CI.

CI only runs a job if its files changed (the filters of the job `changes` in `.github/workflows/test.yml`). Add a new
file that a job depends on to its filter. The Docker job builds the image and lists its tools through the gateway of
the Docker MCP Toolkit; the job server-json validates `server.json` for the MCP Registry.

The package supports Python 3.11.5 and later. CI runs the tests with Python 3.11 and 3.14.

CI also runs [qlty](https://docs.qlty.sh/cli/quickstart) with the plugins of `.qlty/qlty.toml` (among them bandit,
ruff, yamllint, actionlint, zizmor and trufflehog). New code smells against `main` fail a pull request. The Lint
workflow checks Markdown (markdownlint, `.markdownlint-cli2.yaml`), the links of `README.md` (lychee), YAML
(yamllint), the workflows (actionlint) and the syntax of JSON files.

## Tests

Run one test file or one test with:

```sh
uv run pytest tests/test_client.py
uv run pytest tests/test_client.py -k <name>
```

Tests never reach Amazon. Every request goes to a mock of [responses](https://github.com/getsentry/responses), which
serves the pages of `tests/fixtures/<tld>/`, and those of `tests/fixtures/<tld>/native/` in the site's own
language (`--language native`). `tests/conftest.py` saves failed pages to a temporary directory, and the
CLI tests keep the config and cookies there too.

Every line of `amazon_products/` must be covered by tests (`codecov.yml`). Codecov checks the project and the lines a
pull request changes. `mise run test-coverage` shows the coverage locally.

## Amazon

There is no test system. A check by hand runs against Amazon itself. Keep it to what you need to check a change, and
never run it in loops or unattended. Loading many pages quickly can make Amazon answer with a captcha or its bot
protection. CI never calls Amazon.

The client only reads. `READ_ONLY_URLS` in `amazon_products/pages.py` is the allow-list of everything it may request,
and any other URL is refused before it is sent. Only add pages that are read, and only with `GET`. The one
exception is `READ_ONLY_FORMS`: the next page of reviews is loaded by posting a form, as the button of the page does.
Add no other form. Never try to solve
or get around Amazon's bot protection or a captcha: the client reports them as errors.

Pages loaded with a signed-in session contain your name, your delivery address, products you bought and session
tokens. Never commit them, attach them or paste them unchanged. That includes the pages that `--debug` writes to
`./output` (ignored by git) and the pages that could not be read, which are saved to `~/.cache/amazon-products/failed`
(or below `$XDG_CACHE_HOME`). Only fixtures made as described below go into `tests/fixtures/`.

## Documentation

Keep `README.md` in step with the code: commands and options, the JSON output, the library API, the read-only rules,
the limitations and the supported sites. Every link and image in `README.md` uses an absolute URL, as PyPI shows it
outside the repository.

A change that touches what other documents describe updates them in the same change: `SECURITY.md` (what is read,
sent and stored), `docker-mcp.yml` (the server definition of the Docker MCP Toolkit) and `DOCKERHUB.md`.
`DOCKERHUB.md` is the page on Docker Hub, which the publish workflow sets with each newest release: its quick start, commands,
variables, MCP tools and tags follow the README. Docker Hub takes at most 25,000 bytes, and every link uses an absolute
URL.

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org/):

- `feat:` and `fix:` only for changes to the shipped package (`amazon_products/`) that add a feature or fix broken
  behavior.
- `build(deps):` for updates of runtime dependencies (`dependencies` in `pyproject.toml`).
- `chore:` for everything that is not shipped: tooling, CI, config, scripts and dev dependencies (`chore(deps):`).
- `test:` for tests and fixtures, `docs:` for documentation.

Runtime and dev dependencies use exact versions (`==`), except amazon-auth, which is a range so that installations
can share it with other packages.

Pull requests are squash merged with their title as the commit message, so the title must be a conventional commit
too. The Conventional PR Title workflow checks it. [release-please](https://github.com/googleapis/release-please)
creates the releases and the changelog from these commits, and a release is published to PyPI, to Docker Hub and
to the MCP Registry. release-please also sets the version in `server.json`.

## Fixtures

The fixtures are search results pages, product pages, pages of reviews, pages of offers and seller profiles,
reduced to what the parser reads. They come from real pages in three steps.
The examples use `amazon.de`; replace it with your site and `de` with the part after `amazon.`, e.g. `co.uk`.

> [!WARNING]
> The raw pages contain session tokens and, if you are signed in, your name, your address and products you bought.
> Never share them or commit them, and delete them when you are done (step 3).

### 1. Capture the pages

```sh
uv run amazon-products --domain amazon.de --debug --output-dir raw search "usb c kabel" --pages 2
```

This writes every loaded page to the new directory `raw`, as `s_0.html`, `s_1.html` and so on, in the order they were
loaded. Some sites need a signed-in session (`login`), see [README.md](README.md#sign-in). Always capture into a new,
empty directory. A product page (`product B0DXDTX47W`) is written as `B0DXDTX47W_0.html`, the pages of `offers` as
`aodAjaxMain_0.html`, `aodAjaxMain_1.html` and so on, the first page of `reviews B0DXDTX47W --pages 2` (signed in) as
`B0DXDTX47W_0.html` and its second page as `ref=cm_cr_arp_d_paging_btm_2_1.html` (as `index_0.html` if the site
builds its reviews from JSON, as amazon.es does), and a seller profile (`seller A2PGPJL0BBLHLX`) as `sp_0.html`.
Pages in the site's own language are captured with `--language native` and go into `tests/fixtures/<tld>/native/`.

### 2. Extract the fixtures

```sh
uv run python scripts/extract_fixtures.py raw/s_0.html:tests/fixtures/de/search.html \
    raw/s_1.html:tests/fixtures/de/search-page-2.html
```

The script builds a new page from the parts the parser reads: the departments, the sort orders, the filters, the
result count, the results and the link to the next page. It leaves out everything else, among it scripts, the header
with your name and address, the "Purchased …" badges, hidden inputs, tracking parameters of links and all attributes
the parser does not read. Of a product page it keeps the parts listed in `PRODUCT_PARTS`, without the delivery
address, and replaces the names of the reviewers by `Reviewer 1`, `Reviewer 2` and so on, also in the labels of
their review such as "Report review by …", without their pictures and profile links. Of a page of all reviews it keeps the parts listed in `REVIEWS_PARTS`, the reviews and
the button to the next page, anonymized as on a product page, and replaces the settings of the page, which hold your
customer ID and a token, by the path of the next pages and the placeholder token `csrf-token`, and the position of the next page by
`page-2-token` and so on. A later page of reviews
is a stream of JSON updates, not HTML; of it the script keeps the reviews and the button to the page after it. Of a
page that builds its reviews from JSON, and of its later pages, it keeps the fields of that JSON that the parser reads,
with the same placeholders. Of a
page of offers it keeps the title, the offer count and the offers. Of a seller profile it
keeps the parts listed in `SELLER_PARTS`, replaces the names in the feedback by `Customer 1`, `Customer 2` and so
on (in English "By … on" and German "Von … am" bylines; a byline in another form is replaced as a whole), and e-mail addresses and phone numbers, which may be those of a person, by placeholders. The seller IDs in the
links stay, the scan warns about them as possible customer IDs; they are public.

Afterwards it checks every page against the values of your cookie jars (`~/.config/amazonorders/cookies*.json`) and
refuses to write a page that holds one. It then runs `scripts/privacy_scan.py`, which prints a `WARN` line for text
that looks like personal data: e-mail addresses, phone numbers, order numbers, customer IDs, names after "Hello" or
"Deliver to" and postcodes. The value itself is masked. Look at each of them.

Check the pages yourself as well: search them for your name, street, postcode and town.

```sh
grep -rniE "jane|doe|high street|SW1A 1AA" tests/fixtures/de/
```

Then compare what the parser reads from the fixture with the raw page; it must be the same, apart from the
"Purchased …" badges. Write the tests against the fixtures, with the values they show.

### 3. Clean up

```sh
rm -rf raw ~/.cache/amazon-products/failed
```
