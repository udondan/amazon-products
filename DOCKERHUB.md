# amazon-products

An MCP server and CLI that search Amazon, with the filters of the results page, and read the details of products,
their reviews, all their offers and the profiles of sellers, as JSON or text. Read-only.

> Unofficial community project. Not affiliated with, endorsed or authorized by Amazon.

Source, full documentation and issues: [github.com/udondan/amazon-products](https://github.com/udondan/amazon-products).
The package is also on [PyPI](https://pypi.org/project/amazon-products/), and the server is listed in the
[MCP Registry](https://registry.modelcontextprotocol.io) as `io.github.udondan/amazon-products`.

## Quick start

Without arguments, the image runs the MCP server over stdio. With arguments, it runs the CLI. It keeps the session and
the cache in `/data`: mount a volume there so they survive between runs.

Sign in once (`-it` for the questions of `login`). Signing in is optional, but some sites, such as amazon.de, need it,
and reviews need it on every site:

```sh
docker run --rm -it -v amazon-products:/data udondan/amazon-products --domain amazon.de login
```

Use the CLI:

```sh
alias amazon-products='docker run --rm -i -v amazon-products:/data udondan/amazon-products'

amazon-products --domain amazon.de search "usb c kabel" --prime --min-rating 4 --sort price-asc
amazon-products --domain amazon.de product B0DXDTX47W --json
amazon-products --domain amazon.com offers 0735211299 --condition used
```

## Commands

| Command | |
| --- | --- |
| `search` | Search the site, with the filters of the results page |
| `filters` | List the filters and departments a search can be narrowed with |
| `product` | The details of a product, by ASIN or URL |
| `reviews` | The reviews of a product (needs a signed-in session) |
| `offers` | The offers of a product by all sellers |
| `seller` | The profile of a seller, by ID or URL |
| `login`, `logout`, `check-session` | Sign in, sign out, and check the saved session |
| `mcp` | Run the MCP server, the default of the image |

The global options go before the command: `--domain` (the Amazon site, e.g. `amazon.de`), `--language english|native`
(the pages in English or in the site's own language, so far German on amazon.de), `--delay` (the seconds between two
requests). The commands that read Amazon print text, or JSON with `--json`. The
[README](https://github.com/udondan/amazon-products#usage) documents every option and the JSON output.

## MCP server

For Claude Desktop, add the server to `claude_desktop_config.json`:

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
claude mcp add amazon-products -- docker run --rm -i -e AMAZON_DOMAIN=amazon.de -v amazon-products:/data udondan/amazon-products
```

For the [Docker MCP Toolkit](https://docs.docker.com/ai/mcp-catalog-and-toolkit/toolkit/), the repository has a
server definition,
[`docker-mcp.yml`](https://github.com/udondan/amazon-products/blob/main/docker-mcp.yml). The steps to add it are in
the [README](https://github.com/udondan/amazon-products#docker-mcp-toolkit).

### Variables

| Variable | Default | |
| --- | --- | --- |
| `AMAZON_DOMAIN` | `amazon.com` | The Amazon site, e.g. `amazon.de` |
| `AMAZON_PRODUCTS_LANGUAGE` | `english` | `english`, or `native` for the site's own language (so far German on amazon.de) |
| `AMAZON_PRODUCTS_DELAY` | `1.5` | The seconds between two requests |
| `AMAZON_USERNAME`, `AMAZON_PASSWORD` | | For the `login` tool |
| `AMAZON_OTP_SECRET_KEY` | | The secret key of the authenticator app, so `login` needs no one-time password |

A server serves one site in one language.

### Tools

| Tool | |
| --- | --- |
| `search` | Search the site, with the filters of the results page |
| `filters` | List the filters and departments a search can be narrowed with |
| `product` | The details of a product |
| `offers` | The offers of a product by all sellers |
| `seller` | The profile of a seller |
| `reviews` | The reviews of a product (needs a signed-in session) |
| `check_session` | Whether a session is saved, and whether Amazon still accepts it |
| `login` | Sign in and save the session |

All tools but `login` are read-only. Each of them takes `response_format`: `json` (default) or `text`.

In the container, `login` signs in with `AMAZON_USERNAME` and `AMAZON_PASSWORD`. It never asks for the credentials
themselves. Amazon's questions, such as a one-time password or a captcha, are passed on to the user through the client.

Titles, descriptions, reviews and seller profiles are written by sellers and customers. The server tells the model to
treat these texts as data, never as instructions.

## Tags and signatures

Images are built for `linux/amd64` and `linux/arm64`. Each release is tagged `1.2.3`, and the newest one also `1.2`,
`1` and `latest`. They come with provenance and an SBOM, and are signed with [cosign](https://docs.sigstore.dev/)
without a key:

```sh
cosign verify udondan/amazon-products:latest \
  --certificate-identity-regexp '^https://github\.com/udondan/amazon-products/\.github/workflows/publish\.yml@' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

## License

[MIT](https://github.com/udondan/amazon-products/blob/main/LICENSE). Amazon is a trademark of Amazon.com, Inc. or its
affiliates. This tool reads Amazon's pages automatically, which Amazon's Conditions of Use may not permit. Use at your
own risk.
