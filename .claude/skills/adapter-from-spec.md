# adapter-from-spec -- Generate a PICARD adapter from an API spec or documentation

Use this skill when you want to add a new protocol or service as a PICARD storage backend.
Give it a URL (OpenAPI spec, REST docs page, or RFC) and it produces a complete, working
adapter file in `picard/adapters/`.

## When to use

- Adding a new SaaS platform that does not have an adapter yet
- A user pastes an OpenAPI spec URL and asks for an adapter
- You have an RFC number for a protocol (IMAP, CalDAV, WebDAV, etc.)
- Replacing a stub adapter with a real implementation, guided by the provider's docs

## What you need

- The docs URL (OpenAPI/Swagger JSON or YAML: best; REST reference page: good; RFC: good)
- For OpenAPI specs: no API key needed -- the CLI wizard handles it directly
- For HTML/RFC pages: either run `picard wizard <url>` (uses ANTHROPIC_API_KEY) or follow
  the manual steps below in a Claude Code session

---

## Manual procedure (agent follows this when not using `picard wizard`)

### 1. Fetch the spec or docs

```
WebFetch: <url>
```

If the URL is an OpenAPI spec (JSON/YAML starting with `{"openapi":` or `openapi:`),
skip to step 3 -- the wizard CLI can process it directly:

```bash
picard wizard <url> --output-dir picard/adapters/
```

### 2. Identify the key API facts

From the fetched content, extract:

| Field | Where to find it |
|-------|-----------------|
| Base URL | `servers[0].url` (OpenAPI) or first example URL in docs |
| API version | `info.version` or URL path prefix (`/v2/`) |
| Auth type | `securitySchemes` or auth section of docs |
| Token env name | Derive from provider name: `PROVIDER_API_TOKEN` |
| Create endpoint | POST to create the resource type being stored |
| Read endpoint | GET `/{id}` on the same resource |
| Delete endpoint | DELETE `/{id}` |
| List endpoint | GET on the collection, optionally with a filter/search param |
| Content field | The text/body/description field that holds the stored chunk |
| ID field | The field in the POST response that identifies the created resource |
| Rate limit | Docs usually state req/hour or req/min; default 60/min if unstated |
| Health check | Lightest GET endpoint: /me, /user, /version, /ping, or /status |

**Special cases:**
- GraphQL-only APIs (Linear, Shopify Storefront): `_API_VERSION = "graphql"`,
  `_BASE` points to the GraphQL endpoint, `write_chunk` sends a mutation.
- Subdomain APIs (Zendesk, Freshdesk, Salesforce): add `subdomain: str = ""`
  to `__init__` and derive `_BASE` from `f"https://{self._subdomain}.provider.com/api/v2"`.
  Validate subdomain in `write_chunk`, not `__init__`.

### 3. Generate the adapter

Use these module-level constants (required, in this order, after _TOKEN_ENV):

```python
_NAME          = "provider-resource"       # kebab-case registry key
_BASE          = "https://api.example.com" # no trailing slash
_TOKEN_ENV     = "PROVIDER_API_TOKEN"
_API_DOCS_URL  = "https://..."             # canonical docs URL
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"              # today's ISO date
_AUTH_TYPE     = "bearer"                  # bearer | api-key | basic | oauth2 | hmac
```

Complete adapter template:

```python
"""
ProviderResourceAdapter -- stores PICARD chunks as Provider Resource objects.

write_chunk  -> POST /resources
read_chunk   -> GET /resources/{id}
delete_chunk -> DELETE /resources/{id}
list_chunks  -> GET /resources (filter by manifest_id in content field)

Source: <_API_DOCS_URL>
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "provider-resource"
_BASE          = "https://api.provider.com"
_TOKEN_ENV     = "PROVIDER_API_TOKEN"
_API_DOCS_URL  = "https://docs.provider.com/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


@register_adapter
class ProviderResourceAdapter(Adapter):
    """Stores PICARD chunks in Provider resource objects."""

    def __init__(self, api_token: str = "") -> None:
        self._token = api_token or os.getenv(_TOKEN_ENV, "")

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "saas", "category": "crm"},
        )

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._token:
            raise RuntimeError(f"{_TOKEN_ENV} not set")
        chunk_id = uuid.uuid4().hex
        async with aiohttp.ClientSession() as s:
            async with s.post(
                f"{_BASE}/resources",
                headers=self._headers(),
                json={"body": encoded_chunk, "title": f"picard-{chunk_id}"},
            ) as r:
                r.raise_for_status()
                data = await r.json()
        resource_id = data.get("id") or chunk_id
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": resource_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as s:
            async with s.get(
                f"{_BASE}/resources/{loc['id']}",
                headers=self._headers(),
            ) as r:
                r.raise_for_status()
                data = await r.json()
        return data.get("body", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as s:
            async with s.delete(
                f"{_BASE}/resources/{loc['id']}",
                headers=self._headers(),
            ) as r:
                return r.status < 400

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        async with aiohttp.ClientSession() as s:
            async with s.get(
                f"{_BASE}/resources",
                headers=self._headers(),
                params={"limit": 100},
            ) as r:
                if r.status >= 400:
                    return []
                data = await r.json()
        items = data if isinstance(data, list) else data.get("items", [])
        refs = []
        for item in items:
            content = item.get("body", "")
            if manifest_id in content:
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"id": item.get("id", "")}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(
                    f"{_BASE}/me",
                    headers=self._headers(),
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as r:
                    return r.status < 500
        except Exception:
            return False

    async def close(self) -> None:
        pass
```

### 4. Hard rules (verify before writing the file)

1. `if not self._token: raise RuntimeError(...)` goes in `write_chunk` ONLY
2. `__init__` must succeed with zero arguments (registry needs it)
3. `encoded_chunk` is stored verbatim -- never parse or transform it
4. `list_chunks` filters by checking whether `manifest_id` appears in the stored content field
5. `health_check` never raises; returns False on any failure
6. No AI attribution anywhere in the file

### 5. Write and validate

```bash
# Syntax check
python -c "import ast; ast.parse(open('picard/adapters/NEW_FILE.py').read()); print('OK')"

# Registry registration check (zero-arg instantiation)
python -c "from picard.registry import instantiate, list_adapter_types; print('_NAME' in list_adapter_types())"

# Run any existing tests
python -m pytest tests/test_NEW_FILE.py -x -q --tb=short -p no:timeout 2>/dev/null || echo "no test file"
```

### 6. Commit

```
feat(adapters): add {_NAME} adapter from {provider} API docs

Source: {_API_DOCS_URL}
```

No AI attribution. No "Co-Authored-By" lines.

---

## Using the CLI wizard (automated path)

```bash
# OpenAPI spec -- no LLM needed, parses the spec directly
picard wizard https://api.example.com/openapi.json

# HTML docs or RFC -- requires an LLM endpoint
# Default: OpenAI (set PICARD_LLM_KEY or OPENAI_API_KEY)
PICARD_LLM_KEY=sk-... picard wizard https://docs.example.com/api-reference

# Ollama (local, no key required)
PICARD_LLM_URL=http://localhost:11434/v1 PICARD_LLM_MODEL=llama3.2 picard wizard https://...

# LM Studio (local, no key required)
PICARD_LLM_URL=http://localhost:1234/v1 PICARD_LLM_MODEL=qwen2.5-coder-7b picard wizard https://...

# Any OpenAI-compatible cloud (Groq, Together, Fireworks, etc.)
PICARD_LLM_URL=https://api.groq.com/openai/v1 PICARD_LLM_KEY=gsk_... PICARD_LLM_MODEL=llama-3.1-70b-versatile picard wizard https://...

# Dry run -- validate but do not write the file
picard wizard https://... --dry-run

# Specify output directory or filename
picard wizard https://... --output-dir picard/adapters/ --name my_adapter.py

# Check what type of spec was detected
picard wizard https://... --info
```

### LLM environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PICARD_LLM_URL` | `https://api.openai.com/v1` | Base URL of any OpenAI-compatible endpoint |
| `PICARD_LLM_KEY` | (falls back to `OPENAI_API_KEY`) | API key; leave unset for local/keyless endpoints |
| `PICARD_LLM_MODEL` | `gpt-4o` | Model name passed to the endpoint |

The wizard and MCP server (`picard_wizard` tool) both use these same variables.
The web UI reads them via `/api/wizard/llm-config` and shows the current config in the Wizard panel.

The wizard writes the adapter to `picard/adapters/`, validates it, and prints a summary.
Review the output and commit it.

---

## Reference adapters (use as style examples)

- `picard/adapters/hubspot_note_adapter.py` -- SaaS REST with pagination and search
- `picard/adapters/github_gist_note_adapter.py` -- REST with OAuth Bearer
- `picard/adapters/github_discussion_note_adapter.py` -- GraphQL mutation pattern
- `picard/adapters/s3.py` -- cloud storage with SigV4 auth
