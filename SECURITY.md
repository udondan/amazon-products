# Security

## Reporting a vulnerability

Please report vulnerabilities privately through
[GitHub security advisories](https://github.com/udondan/amazon-products/security/advisories/new), not in a public
issue.

## Scope

amazon-products reads Amazon's search results, product pages, reviews, offers and seller profiles and prints them as
text or JSON. It sends requests only to the Amazon site you choose, with the session of amazon-auth, signed in or not.

It only reads. Every request is a `GET`, and every URL is checked against the allow-list `READ_ONLY_URLS` in
`amazon_products/pages.py` before it is requested, including its host. Only the pages it reads are allowed, so no page
of the account, the cart or an order can be requested, even with a signed-in session. The one exception is the next
page of reviews, which the page loads by posting a form: that form is sent only to the URL of `READ_ONLY_FORMS`
(`/portal/customer-reviews/ajax/reviews/get/`), and its redirects are not followed.

`login` asks for your e-mail address, your password and, if enabled, a one-time password. They are sent to Amazon only
and never stored. The session cookies are stored by amazon-auth in `~/.config/amazonorders/cookies.<site>.json` and
shared with the other tools built on amazon-auth. Anyone who can read that file can use your Amazon session. `logout`
ends the session.

Pages loaded with a signed-in session contain personal data: your name, your delivery address, products you bought
and session tokens. They are written to disk in two cases:

- A page that could not be read is saved to `~/.cache/amazon-products/failed` (or below `$XDG_CACHE_HOME`), also
  without `--debug`, so its structure can be analyzed.
- With `--debug`, every loaded page is written to the output directory (`./output` by default, or `--output-dir`).

These files are not anonymized. Delete them when you no longer need them, and never share them unchanged.
`scripts/extract_fixtures.py` and `scripts/privacy_scan.py` turn them into test fixtures without personal data, see
[CONTRIBUTING.md](https://github.com/udondan/amazon-products/blob/main/CONTRIBUTING.md).
