# update-adapter — Verify and update a PICARD adapter's API endpoints

Use this skill to bring one or more adapters up to date against their provider's current
API documentation. It adds `_API_DOCS`, `_API_VERSION`, and `_LAST_VERIFIED` constants,
corrects `_BASE`, and patches any endpoint paths that have drifted.

## When to use

- A health_check is returning unexpected errors on a previously-working adapter.
- An adapter was generated with a guessed `_BASE` (e.g. `https://api.platform.com/v1`)
  and has never been verified against live documentation.
- The provider announced an API version bump or deprecation.
- Running a periodic re-verification wave across the adapter library.

## Metadata block standard

Every adapter should carry these four module-level constants directly below `_TOKEN_ENV`:

```python
_API_DOCS_URL  = "https://developers.example.com/reference"  # canonical docs URL
_API_VERSION   = "v1"                                         # version targeted
_LAST_VERIFIED = "2026-11-01"                                 # ISO date, your session date
_AUTH_TYPE     = "bearer"                                     # bearer | api-key | basic | oauth2 | hmac
```

If the adapter does not have them, add them. If `_API_DOCS_URL` is wrong or a redirect,
update it to the canonical URL you actually used.

## Step-by-step procedure

### 1. Read the adapter

Read the adapter file. Extract:
- `_NAME` — the registry key and adapter identity
- `_BASE` — current base URL (may be a guess)
- `_TOKEN_ENV` — credential environment variable
- `_API_DOCS_URL` — existing docs URL (may be absent)
- `_API_VERSION` — existing version (may be absent)
- `_AUTH_TYPE` — existing auth type (may be absent)
- The endpoint paths used in `write_chunk`, `read_chunk`, `delete_chunk`, `list_chunks`

### 2. Find the official documentation

If `_API_DOCS_URL` is already set, start there. Otherwise, try in this order:

**a) OpenAPI spec registry (fastest):**
Check apis.guru at `https://api.apis.guru/v2/list.json` or search `https://apis.guru/{provider}.com`.
If found, the spec's `info.x-origin[].url` gives the OpenAPI spec URL, and
`info.x-logo.url` / `info.contact.url` often give the canonical docs page.
Covers ~530 providers including GitHub, Stripe, Twilio, Spotify, and most major SaaS.

**b) WebSearch fallback:**
```
WebSearch: "{platform name} REST API reference documentation"
WebSearch: "{platform name} developer docs API endpoints"
```

Prefer results from the provider's own domain (e.g. `developer.platform.com`,
`api-docs.platform.com`, `docs.platform.com/api`). Avoid third-party aggregators
unless the provider has no first-party docs.

If search results are ambiguous, fetch the candidate URL and confirm it shows
endpoint paths and HTTP methods.

Record the canonical docs URL -- this becomes `_API_DOCS_URL`.

**Special cases:**
- **GraphQL-only** (Linear, Shopify Storefront, GitHub v4): set `_AUTH_TYPE = "bearer"`,
  `_API_VERSION = "graphql"`, and note the GraphQL endpoint in `_BASE`. The adapter's
  HTTP calls will be POSTs to `_BASE` with a JSON body `{"query": "..."}`.
- **Subdomain APIs** (Zendesk, Freshdesk, Salesforce): the adapter must accept
  `subdomain` or `instance_url` in `__init__`. If the current adapter hardcodes a base URL,
  update it to use `f"https://{self._subdomain}.{provider}.com/api/v2"` and add `subdomain`
  as a constructor parameter with a safe default of `""` (validated in `write_chunk`).

### 3. Extract correct endpoint information

From the documentation, identify:
- The correct base URL (scheme + host + version prefix, no trailing slash)
- The path for creating a resource (used in `write_chunk`)
- The path for reading a resource by ID (used in `read_chunk`)
- The path for deleting a resource by ID (used in `delete_chunk`)
- The path for listing resources (used in `list_chunks`)
- The authentication scheme (Bearer token, API key header name, Basic Auth, etc.)
- Any required request/response field names that differ from what the adapter uses
- Rate limit information for the `AdapterProfile`

### 4. Compare and decide

Compare the docs findings against the current adapter implementation.

**No changes needed** if:
- `_BASE` matches the documented base URL
- Endpoint paths are correct
- Auth header name and format match

**Update needed** if any of the above differ, OR if `_API_DOCS_URL` / `_API_VERSION` /
`_LAST_VERIFIED` are missing.

### 5. Apply updates

Edit the adapter file. Changes in order:

1. Update `_BASE` if the base URL differs.
2. Add or update `_API_DOCS_URL`, `_API_VERSION`, `_LAST_VERIFIED`, `_AUTH_TYPE` constants below `_TOKEN_ENV`.
3. Fix endpoint paths in method bodies if they differ from documentation.
4. Fix auth header names or format if they differ.
5. Fix required JSON field names in request/response parsing if they differ.
6. Update `rate_limit_per_min` in `profile()` if the docs specify a different limit.

Do NOT change the class structure, method signatures, error handling logic, or
caching patterns unless the API itself requires it.

### 6. Verify the token-check placement

Confirm that credential validation (`if not self._token: raise RuntimeError(...)`) is
in `write_chunk`, NOT in `__init__`. The registry instantiates adapters with no
arguments; a RuntimeError in `__init__` breaks auto-discovery.

Correct pattern:
```python
async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
    if not self._token:
        raise RuntimeError(f"{_TOKEN_ENV} not set")
    ...
```

### 7. Update the API docs URL itself

If during step 2 you discover that the URL recorded in `_API_DOCS_URL` has moved
(redirect, domain change, docs platform migration), update `_API_DOCS_URL` to the
canonical destination URL. You can verify whether a redirect is permanent by fetching
the URL and checking whether the response is 301 (permanent) vs 302/307 (temporary).
Note the old URL in a comment only if it is a temporary redirect and the old URL may
still be useful as a shorthand or login entry point.

### 8. Run the adapter's test

```bash
python -m pytest tests/test_{adapter_module_name}.py -x -q --tb=short
```

If no test file exists, instantiate the adapter (no args) and call `profile()` to
confirm it loads without error:
```bash
python -c "from picard.registry import instantiate; a = instantiate('{_NAME}'); print(a.profile())"
```

### 9. Commit

```
fix({_NAME}): update API endpoints from {provider} docs

_BASE corrected, _API_DOCS_URL/_API_VERSION/_LAST_VERIFIED added.
Source: {_API_DOCS_URL}
```

No AI attribution. No "Co-Authored-By" or "Generated with" lines.

---

## Batch / wave operation

To update a large batch of adapters, work in waves of 20-50 adapters at a time.

### Identify candidates

Adapters that need verification have one or more of:
- `_BASE` matching `https://api.{something}.com/v1` with no `_API_DOCS`
- `_API_DOCS` absent
- `_LAST_VERIFIED` more than 6 months old

Find them:
```bash
python -c "
import os
adapters_dir = 'picard/adapters'
needs_work = []
for f in sorted(os.listdir(adapters_dir)):
    if not f.endswith('.py') or f.startswith('__') or f == 'base.py':
        continue
    src = open(f'picard/adapters/{f}', encoding='utf-8', errors='ignore').read()
    if '_API_DOCS_URL' not in src:
        needs_work.append(f)
print(f'{len(needs_work)} adapters missing _API_DOCS_URL')
for f in needs_work[:20]:
    print(' ', f)
"
```

### Wave strategy

- Group adapters by provider family (all hubspot_* together, all jira_* together).
- Providers with shared `_BASE` and auth scheme need one docs lookup, then apply to all
  adapters in the family.
- Update the shared `_BASE` constant in each file; `_API_DOCS` and `_LAST_VERIFIED`
  are set identically across the family.

### Commit per wave

Commit each wave as one commit:
```
fix(adapters): verify endpoints for {provider-family} family ({n} adapters)
```

---

## Updating the docs URL registry

If you find that a docs URL has permanently moved (HTTP 301 with a new canonical URL),
update every adapter in that family that references the old URL. You can find them:

```bash
# Find all adapters referencing a moved docs URL
grep -r "OLD_URL_FRAGMENT" picard/adapters/ -l
# Find all adapters missing _API_DOCS_URL entirely
grep -rL "_API_DOCS_URL" picard/adapters/*.py
```

Then edit each file's `_API_DOCS_URL` to the new URL and re-set `_LAST_VERIFIED` to today.

---

## Known approximate-endpoint families (start here for bulk waves)

These families are known to use guessed `https://api.{X}.com/v1` base URLs and need
verification in priority order:

1. **SaaS CRM/project management** — bamboohr, freshdesk, zendesk, monday, clickup,
   asana, notion, airtable, pipedrive, salesforce, zoho families
2. **Communication/messaging** — sendgrid, mailchimp, twilio, vonage, messagebird
3. **Developer tooling** — github, gitlab, bitbucket, jfrog, sonarqube, snyk families
4. **E-commerce** — shopify, bigcommerce, woocommerce, stripe, square families
5. **Analytics/monitoring** — datadog, newrelic, splunk, mixpanel, segment families
6. **Cloud/infra** — digitalocean, linode/akamai, vultr, hetzner families

Within each family, one docs lookup covers all adapters sharing the same provider.
