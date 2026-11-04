"""Adapter wizard -- generate a PICARD storage adapter from an API spec or docs URL.

For OpenAPI/Swagger specs: parses the spec directly, no LLM required.
For HTML docs pages and RFC documents: calls an OpenAI-compatible LLM API.

LLM configuration (env vars):
    PICARD_LLM_URL    Base URL of an OpenAI-compatible endpoint.
                      Default: https://api.openai.com/v1
                      Ollama:  http://localhost:11434/v1
                      LM Studio: http://localhost:1234/v1
    PICARD_LLM_KEY    API key (leave empty or unset for local/keyless endpoints).
    PICARD_LLM_MODEL  Model name. Default: gpt-4o

Usage via CLI:
    picard wizard https://api.example.com/openapi.json
    picard wizard https://docs.example.com/api-reference
    PICARD_LLM_URL=http://localhost:11434/v1 PICARD_LLM_MODEL=llama3.2 picard wizard https://...
"""
from __future__ import annotations

import ast
import json
import os
import re
import textwrap
from datetime import date
from pathlib import Path
from typing import Any

import httpx

_ADAPTERS_DIR = Path(__file__).parent / "adapters"
_TODAY = date.today().isoformat()

# --------------------------------------------------------------------------- #
# LLM configuration -- OpenAI-compatible                                      #
# --------------------------------------------------------------------------- #

_DEFAULT_LLM_URL = "https://api.openai.com/v1"
_DEFAULT_LLM_MODEL = "gpt-4o"


def llm_config() -> tuple[str, str, str]:
    """Return (base_url, api_key, model).

    Priority: ~/.picard/picard.toml [llm] > env vars > defaults.
    """
    toml_llm: dict = {}
    try:
        import tomllib
        _cfg_path = Path.home() / ".picard" / "picard.toml"
        if _cfg_path.exists():
            with open(_cfg_path, "rb") as _f:
                toml_llm = tomllib.load(_f).get("llm", {})
    except Exception:
        pass

    url = (toml_llm.get("url") or os.getenv("PICARD_LLM_URL", _DEFAULT_LLM_URL)).rstrip("/")
    key = toml_llm.get("key") or os.getenv("PICARD_LLM_KEY", os.getenv("OPENAI_API_KEY", ""))
    model = toml_llm.get("model") or os.getenv("PICARD_LLM_MODEL", _DEFAULT_LLM_MODEL)
    return url, key, model

# --------------------------------------------------------------------------- #
# System prompt used when calling the LLM for non-OpenAPI specs               #
# --------------------------------------------------------------------------- #

_SYSTEM_PROMPT = textwrap.dedent("""
You are generating a PICARD storage adapter. PICARD is an encrypt-chunk-scatter
storage system. Adapters are Python classes that store opaque encrypted text blobs
("chunks") on a remote service using that service's own API.

## Adapter interface (must implement all methods)

```python
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

@register_adapter
class MyAdapter(Adapter):
    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef: ...
    async def read_chunk(self, ref: StoredChunkRef) -> str: ...
    async def delete_chunk(self, ref: StoredChunkRef) -> bool: ...
    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]: ...
    async def health_check(self) -> bool: ...
    async def close(self) -> None: ...
    def profile(self) -> AdapterProfile: ...
```

StoredChunkRef: adapter_name (str) + location (str -- store as JSON).
AdapterProfile: name, max_chunk_bytes, persistent, ordered, rate_limit_per_min, tags.

## Required module-level constants (in this order, after imports)

```python
_NAME          = "provider-resource"       # kebab-case, unique registry key
_BASE          = "https://api.example.com" # no trailing slash, no version in path
_TOKEN_ENV     = "PROVIDER_API_TOKEN"      # env var name for credentials
_API_DOCS_URL  = "https://..."             # canonical docs URL used as source
_API_VERSION   = "v1"                      # API version string ("graphql" for GraphQL APIs)
_LAST_VERIFIED = "{today}"                 # ISO date
_AUTH_TYPE     = "bearer"                  # bearer | api-key | basic | oauth2 | hmac
```

## Hard rules

1. Credential check (`if not self._token: raise RuntimeError(...)`) goes in
   write_chunk ONLY. __init__ must succeed with no arguments (registry needs it).
2. Use aiohttp for HTTP. All adapter methods are async.
3. encoded_chunk is already in PCHK wire format -- store it verbatim as the
   text/body/content/description field of the remote resource.
4. list_chunks must filter results by checking whether manifest_id appears in
   the stored content. Do not filter by tag or metadata.
5. health_check must use a lightweight GET endpoint (user info, version, ping).
   Return False (never raise) if the token is missing or the request fails.
6. No comments unless they explain a non-obvious constraint. No AI attribution.
   No "Generated with" or "Co-Authored-By" text anywhere.

## Mapping rules (apply to the API docs below)

- POST to create resource -> write_chunk (store encoded_chunk in the text/body field)
- GET resource by ID     -> read_chunk (return the text/body field)
- DELETE resource by ID  -> delete_chunk
- GET list / search      -> list_chunks (filter items where content contains manifest_id)
- GET /user, /me, /ping, or equivalent -> health_check

## Output format

Output a SINGLE Python code block with the complete adapter file and nothing else.
No explanation, no markdown prose before or after the code block.
""").strip().replace("{today}", _TODAY)


# --------------------------------------------------------------------------- #
# Spec fetching                                                                #
# --------------------------------------------------------------------------- #

async def fetch_content(url: str) -> tuple[str, str]:
    """Fetch URL and return (content_type, body_text). Follows redirects."""
    headers = {
        "User-Agent": "PICARD-wizard/0.5 (adapter generator; +https://github.com/neitzert/picard)",
        "Accept": "application/json,application/yaml,text/html,text/plain,*/*",
    }
    async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
        resp = await client.get(url, headers=headers)
        resp.raise_for_status()
        ct = resp.headers.get("content-type", "").split(";")[0].strip()
        return ct, resp.text


# --------------------------------------------------------------------------- #
# Spec type detection                                                          #
# --------------------------------------------------------------------------- #

def detect_spec_type(url: str, content_type: str, text: str) -> str:
    """Return 'openapi', 'rfc', or 'html'."""
    url_lower = url.lower()

    # RFC by URL
    if any(h in url_lower for h in ("rfc-editor.org", "datatracker.ietf.org", "/rfc/")):
        return "rfc"

    # OpenAPI by content-type
    if content_type in ("application/json", "application/x-yaml", "text/yaml",
                        "application/openapi+json", "application/openapi+yaml"):
        stripped = text.strip()
        if stripped.startswith("{") or stripped.startswith("openapi:") or stripped.startswith("swagger:"):
            return "openapi"

    # OpenAPI by content
    stripped = text.strip()
    if stripped.startswith(("{", "---", "openapi:", "swagger:")):
        try:
            obj = json.loads(stripped) if stripped.startswith("{") else {}
            if "openapi" in obj or "swagger" in obj or "paths" in obj:
                return "openapi"
        except Exception:
            pass
        if re.search(r"^(openapi|swagger)\s*:", stripped[:200], re.M):
            return "openapi"

    return "html"


# --------------------------------------------------------------------------- #
# OpenAPI parser                                                               #
# --------------------------------------------------------------------------- #

def _parse_openapi_spec(text: str) -> dict[str, Any]:
    """Parse an OpenAPI 2/3 spec and extract adapter-relevant fields."""
    # Try JSON first, then YAML
    try:
        spec: dict = json.loads(text)
    except Exception:
        try:
            import yaml  # type: ignore
            spec = yaml.safe_load(text)
        except Exception:
            raise ValueError("Could not parse spec as JSON or YAML")

    info = spec.get("info", {})
    title: str = info.get("title", "Unknown")
    version: str = info.get("version", "v1")

    # Base URL
    base_url = ""
    if "servers" in spec and spec["servers"]:
        raw = spec["servers"][0].get("url", "").rstrip("/")
        # Relative server URL -- store as-is; caller should prefix with origin if needed
        base_url = raw
    elif "host" in spec:
        scheme = (spec.get("schemes") or ["https"])[0]
        base_path = spec.get("basePath", "")
        base_url = f"{scheme}://{spec['host']}{base_path}".rstrip("/")

    # Auth type
    auth_type = "bearer"
    security_schemes = (
        spec.get("securityDefinitions") or
        (spec.get("components") or {}).get("securitySchemes") or {}
    )
    for name, scheme in security_schemes.items():
        t = (scheme.get("type") or "").lower()
        s = (scheme.get("scheme") or "").lower()
        loc = (scheme.get("in") or "").lower()
        if t == "http" and s in ("bearer", "token"):
            auth_type = "bearer"
            break
        if t == "http" and s == "basic":
            auth_type = "basic"
            break
        if t == "apikey" and loc == "header":
            auth_type = "api-key"
            break
        if t == "oauth2":
            auth_type = "oauth2"
            break

    # Rate limit from x-ratelimit extension
    rate_limit = int(info.get("x-ratelimit-limit", 60))

    # Docs URL
    docs_url = (info.get("x-origin") or [{}])[0].get("url", "") if isinstance(info.get("x-origin"), list) else ""
    if not docs_url:
        docs_url = info.get("contact", {}).get("url", "")
    if not docs_url:
        docs_url = info.get("externalDocs", {}).get("url", spec.get("externalDocs", {}).get("url", ""))
    if not docs_url and base_url:
        docs_url = base_url.rstrip("/") + "/docs"

    # Find the most prominent CRUD resource group
    paths: dict = spec.get("paths", {})
    resource_info = _find_crud_resource(paths)

    return {
        "title": title,
        "version": version,
        "base_url": base_url,
        "auth_type": auth_type,
        "rate_limit": rate_limit,
        "docs_url": docs_url,
        "resource": resource_info,
        "spec_version": "3" if "openapi" in spec else "2",
    }


def _find_crud_resource(paths: dict) -> dict:
    """Find the best CRUD candidate in the paths object."""
    # Score each path group: collection path + item path
    candidates: list[tuple[int, str, str, dict]] = []  # (score, collection, item, ops)

    for path, path_item in paths.items():
        ops = {m: path_item[m] for m in ("get", "post", "put", "patch", "delete") if m in path_item}
        if not ops:
            continue

        # Collection paths end without {id} param
        if not re.search(r"\{[^}]+\}$", path):
            score = 0
            if "post" in ops:
                score += 10
            if "get" in ops:
                score += 5
            # Find corresponding item path
            item_path = ""
            for p2 in paths:
                if p2.startswith(path) and re.search(r"\{[^}]+\}$", p2):
                    item_ops = paths[p2]
                    if "get" in item_ops or "delete" in item_ops:
                        item_path = p2
                        score += 20
                        break
            candidates.append((score, path, item_path, ops))

    if not candidates:
        return {}

    candidates.sort(key=lambda x: -x[0])
    _, collection_path, item_path, collection_ops = candidates[0]

    # Extract request body field for POST
    write_body_field = "body"
    post_op = collection_ops.get("post", {})
    req_body = post_op.get("requestBody", {})
    for ct, ct_schema in (req_body.get("content") or {}).items():
        schema = ct_schema.get("schema", {})
        props = schema.get("properties", {})
        for field in ("body", "content", "text", "description", "note", "message", "data"):
            if field in props:
                write_body_field = field
                break
        break

    # Extract response ID field
    id_field = "id"
    responses = post_op.get("responses", {})
    for code in ("200", "201"):
        resp = responses.get(code, {})
        for ct, ct_schema in (resp.get("content") or {}).items():
            schema = ct_schema.get("schema", {})
            props = schema.get("properties", {})
            for field in ("id", "uuid", "key", "objectId"):
                if field in props:
                    id_field = field
                    break
            break

    # Extract list items field
    get_op = collection_ops.get("get", {})
    list_items_field = "items"
    list_responses = get_op.get("responses", {})
    for code in ("200",):
        resp = list_responses.get(code, {})
        for ct, ct_schema in (resp.get("content") or {}).items():
            schema = ct_schema.get("schema", {})
            props = schema.get("properties", {})
            for field in ("items", "results", "data", "records", "objects"):
                if field in props:
                    list_items_field = field
                    break
            break

    # Derive resource name from collection path
    resource_name = collection_path.strip("/").split("/")[-1].rstrip("s")  # naive singularization

    return {
        "collection_path": collection_path,
        "item_path": item_path,
        "write_body_field": write_body_field,
        "id_field": id_field,
        "list_items_field": list_items_field,
        "resource_name": resource_name,
    }


# --------------------------------------------------------------------------- #
# Code generation from parsed OpenAPI                                         #
# --------------------------------------------------------------------------- #

def _adapter_name_from_url(url: str, title: str) -> tuple[str, str]:
    """Derive (registry_name, class_name) from a URL and spec title."""
    # Use title first
    words = re.sub(r"[^a-zA-Z0-9]", " ", title).split()
    words = [w.lower() for w in words if w.lower() not in ("api", "the", "a", "an", "for")]
    if words:
        registry = "-".join(words[:3])
        class_name = "".join(w.capitalize() for w in words[:3]) + "Adapter"
    else:
        # Fall back to domain
        from urllib.parse import urlparse
        host = urlparse(url).hostname or "unknown"
        parts = [p for p in host.split(".") if p not in ("api", "www", "com", "io", "net", "org")]
        registry = "-".join(parts[:2]) if parts else "unknown"
        class_name = "".join(p.capitalize() for p in parts[:2]) + "Adapter" if parts else "UnknownAdapter"
    return registry, class_name


def generate_from_openapi(url: str, text: str) -> str:
    """Generate adapter Python code from a parsed OpenAPI spec."""
    from urllib.parse import urlparse
    info = _parse_openapi_spec(text)
    res = info.get("resource", {})
    registry_name, class_name = _adapter_name_from_url(url, info["title"])
    provider = info["title"].replace(" API", "").replace(" REST", "").strip()
    token_env = re.sub(r"[^A-Z0-9]", "_", registry_name.upper()) + "_API_TOKEN"
    resource_type = (res.get("resource_name") or "resource").replace("-", " ")
    collection_path = res.get("collection_path", "/items")
    item_path = res.get("item_path") or (collection_path + "/{id}")
    write_field = res.get("write_body_field", "body")
    id_field = res.get("id_field", "id")
    list_field = res.get("list_items_field", "items")

    # Fix relative server URLs by prepending origin from the spec URL
    base_url = info["base_url"]
    if base_url and not base_url.startswith("http"):
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        base_url = origin + (base_url if base_url.startswith("/") else "/" + base_url)
        info = {**info, "base_url": base_url}

    # Derive the static prefix of item_path up to the {param} placeholder
    # e.g. "/pet/{petId}" -> "/pet/"  so generated code does _BASE + "/pet/" + str(loc["id"])
    item_path_prefix = re.sub(r"\{[^}]+\}.*$", "", item_path)  # "/pet/{petId}" -> "/pet/"
    if not item_path_prefix.endswith("/"):
        item_path_prefix += "/"

    # Build health check path (use /me, /user, or /version if available -- else collection)
    health_path = collection_path + "?limit=1"

    # Auth header
    if info["auth_type"] == "bearer":
        auth_expr = '{"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}'
    elif info["auth_type"] == "api-key":
        auth_expr = '{"X-Api-Key": self._token, "Content-Type": "application/json"}'
    elif info["auth_type"] == "basic":
        auth_expr = (
            '{"Authorization": "Basic " + __import__("base64").b64encode('
            'f"{self._token}:".encode()).decode(), "Content-Type": "application/json"}'
        )
    else:
        auth_expr = '{"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}'

    code = textwrap.dedent(f'''
        """
        {class_name} -- stores PICARD chunks as {provider} {resource_type} objects.

        write_chunk creates a {resource_type} via POST {collection_path}.
        read_chunk fetches via GET {item_path}.
        list_chunks searches {resource_type} objects whose {write_field} contains the manifest ID.

        Source: {info["docs_url"] or url}
        """
        from __future__ import annotations

        import json
        import os
        import uuid
        from typing import Sequence

        import aiohttp

        from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
        from picard.registry import register_adapter

        _NAME          = "{registry_name}"
        _BASE          = "{base_url}"
        _TOKEN_ENV     = "{token_env}"
        _API_DOCS_URL  = "{info["docs_url"] or url}"
        _API_VERSION   = "{info["version"]}"
        _LAST_VERIFIED = "{_TODAY}"
        _AUTH_TYPE     = "{info["auth_type"]}"


        @register_adapter
        class {class_name}(Adapter):
            """Stores PICARD chunks in {provider} {resource_type} objects."""

            def __init__(self, api_token: str = "") -> None:
                self._token = api_token or os.getenv(_TOKEN_ENV, "")

            def profile(self) -> AdapterProfile:
                return AdapterProfile(
                    name=_NAME, max_chunk_bytes=65536, persistent=True,
                    ordered=False, rate_limit_per_min={info["rate_limit"]},
                    tags={{"substrate": "saas"}},
                )

            def _headers(self) -> dict:
                return {auth_expr}

            async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
                if not self._token:
                    raise RuntimeError(f"{{_TOKEN_ENV}} not set")
                chunk_id = uuid.uuid4().hex
                async with aiohttp.ClientSession() as s:
                    async with s.post(
                        f"{{_BASE}}{collection_path}",
                        headers=self._headers(),
                        json={{"{write_field}": encoded_chunk, "id": chunk_id}},
                    ) as r:
                        r.raise_for_status()
                        data = await r.json()
                resource_id = data.get("{id_field}") or chunk_id
                return StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({{"id": resource_id}}),
                )

            async def read_chunk(self, ref: StoredChunkRef) -> str:
                loc = json.loads(ref.location)
                async with aiohttp.ClientSession() as s:
                    async with s.get(
                        _BASE + "{item_path_prefix}" + str(loc["id"]),
                        headers=self._headers(),
                    ) as r:
                        r.raise_for_status()
                        data = await r.json()
                return data.get("{write_field}", "")

            async def delete_chunk(self, ref: StoredChunkRef) -> bool:
                loc = json.loads(ref.location)
                async with aiohttp.ClientSession() as s:
                    async with s.delete(
                        _BASE + "{item_path_prefix}" + str(loc["id"]),
                        headers=self._headers(),
                    ) as r:
                        return r.status < 400

            async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
                async with aiohttp.ClientSession() as s:
                    async with s.get(
                        f"{{_BASE}}{collection_path}",
                        headers=self._headers(),
                        params={{"limit": 100}},
                    ) as r:
                        if r.status >= 400:
                            return []
                        data = await r.json()
                items = data if isinstance(data, list) else data.get("{list_field}", [])
                refs = []
                for item in items:
                    content = item.get("{write_field}", "")
                    if manifest_id in content:
                        refs.append(StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps({{"id": item.get("{id_field}", "")}}),
                        ))
                return refs

            async def health_check(self) -> bool:
                if not self._token:
                    return False
                try:
                    async with aiohttp.ClientSession() as s:
                        async with s.get(
                            f"{{_BASE}}{health_path}",
                            headers=self._headers(),
                            timeout=aiohttp.ClientTimeout(total=5),
                        ) as r:
                            return r.status < 500
                except Exception:
                    return False

            async def close(self) -> None:
                pass
    ''').lstrip()

    return code


# --------------------------------------------------------------------------- #
# LLM-assisted generation (HTML / RFC)                                        #
# --------------------------------------------------------------------------- #

def _strip_html(text: str) -> str:
    """Remove style/script blocks and HTML tags, collapse whitespace."""
    text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.S | re.I)
    text = re.sub(r"<script[^>]*>.*?</script>", "", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


async def generate_via_llm(url: str, text: str, spec_type: str) -> str:
    """Call an OpenAI-compatible LLM to generate an adapter from HTML docs or RFC text."""
    llm_url, api_key, model = llm_config()

    # Local/keyless endpoints (Ollama, LM Studio) work without a key
    if not api_key and llm_url == _DEFAULT_LLM_URL:
        raise RuntimeError(
            "No LLM API key configured. Set PICARD_LLM_KEY (or OPENAI_API_KEY) for cloud "
            "endpoints, or set PICARD_LLM_URL to a local endpoint (e.g. Ollama at "
            "http://localhost:11434/v1) which does not need a key.\n"
            "For OpenAPI/Swagger specs, no LLM is required at all."
        )

    # Strip HTML tags before truncating so the LLM gets actual spec content
    if spec_type == "html" or text.strip().startswith("<"):
        text = _strip_html(text)

    # Truncate to ~40k chars to stay within context budget
    max_chars = 40_000
    if len(text) > max_chars:
        text = text[:max_chars] + "\n\n[... content truncated ...]"

    source_label = "RFC document" if spec_type == "rfc" else "API documentation page"
    user_message = (
        f"Generate a PICARD storage adapter for the following {source_label}.\n"
        f"Source URL: {url}\n\n"
        f"---\n{text}\n---"
    )

    payload = {
        "model": model,
        "max_tokens": 4096,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
    }

    headers: dict[str, str] = {"content-type": "application/json"}
    if api_key:
        headers["authorization"] = f"Bearer {api_key}"

    endpoint = f"{llm_url}/chat/completions"

    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(endpoint, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    raw = data["choices"][0]["message"]["content"]
    return _extract_code_block(raw)


def _extract_code_block(text: str) -> str:
    """Extract the first Python code block from an LLM response."""
    # ```python ... ```
    m = re.search(r"```python\s*\n(.*?)```", text, re.S)
    if m:
        return m.group(1)
    # ``` ... ``` without language tag
    m = re.search(r"```\s*\n(.*?)```", text, re.S)
    if m:
        return m.group(1)
    # No fences -- return the whole thing (the model sometimes outputs bare code)
    return text.strip()


# --------------------------------------------------------------------------- #
# Validation                                                                   #
# --------------------------------------------------------------------------- #

_REQUIRED_METHODS = {"write_chunk", "read_chunk", "delete_chunk", "list_chunks", "health_check", "close"}
_REQUIRED_CONSTANTS = {"_NAME", "_BASE", "_TOKEN_ENV", "_API_DOCS_URL", "_API_VERSION", "_LAST_VERIFIED", "_AUTH_TYPE"}


# Calls allowed while a module is being imported (constants, loggers, locks).
# Anything else at module or class level would run as soon as the adapter is
# imported, which happens for every installed adapter at startup.
_IMPORT_TIME_CALLS = frozenset({
    "frozenset", "set", "dict", "list", "tuple", "str", "int", "float", "bool",
    "bytes", "re.compile", "logging.getLogger", "os.environ.get", "os.getenv",
    "Path", "pathlib.Path", "field", "dataclasses.field", "dataclass",
    "dataclasses.dataclass", "threading.Lock", "threading.RLock", "defaultdict",
    "collections.defaultdict", "OrderedDict", "collections.OrderedDict",
    "TypeVar", "staticmethod", "classmethod", "property",
    # pure helpers
    "struct.pack", "struct.Struct", "struct.calcsize", "hasattr", "len",
    "os.path.join", "os.uname", "base64.b64decode", "base64.urlsafe_b64decode",
    "bytes.fromhex",
})


def _dotted_name(node: ast.AST) -> str:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return ""


def _expr_runs_only_safe_calls(node: ast.AST | None) -> bool:
    if node is None:
        return True
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            name = _dotted_name(sub.func)
            if name not in _IMPORT_TIME_CALLS and not name.endswith(("Error", "Exception", "Warning")):
                return False
        if isinstance(sub, (ast.Await, ast.Yield, ast.YieldFrom)):
            return False
    return True


# A decorator is a call into whatever it names, so a bare ``@helper`` defined in
# the same file would run its body at import. Only well-known ones are allowed.
_SAFE_DECORATORS = frozenset({
    "staticmethod", "classmethod", "property", "dataclass", "dataclasses.dataclass",
    "abstractmethod", "abc.abstractmethod", "override", "typing.override",
    "overload", "typing.overload", "final", "typing.final", "functools.wraps",
    "contextmanager", "contextlib.contextmanager", "asynccontextmanager",
    "contextlib.asynccontextmanager", "lru_cache", "functools.lru_cache",
    "cache", "functools.cache",
})


def _decorator_is_safe(dec: ast.AST, extra: frozenset[str] = frozenset()) -> bool:
    target = dec.func if isinstance(dec, ast.Call) else dec
    name = _dotted_name(target)
    if name.rsplit(".", 1)[-1] in ("setter", "getter", "deleter") and "." in name:
        return True  # accessor of a property defined earlier in the class
    if name not in _SAFE_DECORATORS and name not in extra:
        return False
    return not isinstance(dec, ast.Call) or all(
        _expr_runs_only_safe_calls(a) for a in [*dec.args, *[k.value for k in dec.keywords]]
    )


def _def_header_is_safe(node: ast.AST, extra: frozenset[str] = frozenset()) -> bool:
    """Decorators, default arguments and base classes run at definition time."""
    if not all(_decorator_is_safe(d, extra) for d in getattr(node, "decorator_list", [])):
        return False
    exprs: list[ast.AST | None] = []
    if isinstance(node, ast.ClassDef):
        exprs += list(node.bases) + [k.value for k in node.keywords]
    else:
        args = node.args  # type: ignore[attr-defined]
        exprs += list(args.defaults) + [d for d in args.kw_defaults if d is not None]
    return all(_expr_runs_only_safe_calls(e) for e in exprs)


def _is_main_guard(node: ast.If) -> bool:
    t = node.test
    return (
        isinstance(t, ast.Compare)
        and isinstance(t.left, ast.Name) and t.left.id == "__name__"
        and len(t.comparators) == 1
        and isinstance(t.comparators[0], ast.Constant)
        and t.comparators[0].value == "__main__"
    )


def _import_time_problems(
    body: list[ast.stmt], where: str = "module",
    extra: frozenset[str] = frozenset(),
) -> list[str]:
    problems: list[str] = []
    for stmt in body:
        if isinstance(stmt, (ast.Import, ast.ImportFrom, ast.Pass)):
            continue
        if isinstance(stmt, ast.Raise):
            # e.g. re-raising ImportError for a missing optional dependency
            if not _expr_runs_only_safe_calls(stmt.exc):
                problems.append(f"line {stmt.lineno}: raise expression calls code at import time")
            continue
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not _def_header_is_safe(stmt, extra):
                problems.append(f"line {stmt.lineno}: decorator or default argument runs code at import time")
        elif isinstance(stmt, ast.ClassDef):
            if not _def_header_is_safe(stmt, extra):
                problems.append(f"line {stmt.lineno}: class header runs code at import time")
            problems += _import_time_problems(stmt.body, f"class {stmt.name}", extra)
        elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
            continue  # docstring
        elif isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            if not _expr_runs_only_safe_calls(getattr(stmt, "value", None)):
                problems.append(f"line {stmt.lineno}: assignment calls code at import time")
        elif isinstance(stmt, ast.Try):
            for block in (stmt.body, stmt.orelse, stmt.finalbody, *[h.body for h in stmt.handlers]):
                problems += _import_time_problems(block, where, extra)
        elif isinstance(stmt, ast.If) and _is_main_guard(stmt):
            continue  # only runs when executed as a script, never on import
        elif isinstance(stmt, ast.If):
            if not _expr_runs_only_safe_calls(stmt.test):
                problems.append(f"line {stmt.lineno}: condition calls code at import time")
            problems += _import_time_problems(stmt.body, where, extra)
            problems += _import_time_problems(stmt.orelse, where, extra)
        else:
            problems.append(
                f"line {stmt.lineno}: {type(stmt).__name__} statement in {where} body "
                f"would run at import time"
            )
    return problems


def validate_adapter_code(code: str) -> list[str]:
    """Return a list of problems found in the generated adapter code."""
    problems: list[str] = []

    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"SyntaxError: {e}"]

    # Check module-level constants
    assigned = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    assigned.add(target.id)

    for const in _REQUIRED_CONSTANTS:
        if const not in assigned:
            problems.append(f"Missing module-level constant: {const}")

    # Check class and methods
    classes = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
    if not classes:
        problems.append("No class definition found")
        return problems

    def _is_adapter(c: ast.ClassDef) -> bool:
        return any(_dotted_name(b).rsplit(".", 1)[-1] == "Adapter" for b in c.bases)

    cls = next((c for c in classes if _is_adapter(c)), classes[0])
    methods = {n.name for n in ast.walk(cls) if isinstance(n, ast.FunctionDef) or isinstance(n, ast.AsyncFunctionDef)}
    for method in _REQUIRED_METHODS:
        if method not in methods:
            problems.append(f"Missing method: {method}")

    # Check that __init__ has no non-default args (besides self)
    for node in ast.walk(cls):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "__init__":
            args = node.args
            required = len(args.args) - 1 - len(args.defaults)  # subtract self
            if required > 0:
                problems.append(f"__init__ has {required} required argument(s) -- must be zero for registry")

    # Check no RuntimeError in __init__
    for node in ast.walk(cls):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "__init__":
            for child in ast.walk(node):
                if isinstance(child, ast.Raise):
                    problems.append("RuntimeError in __init__ -- move credential check to write_chunk")
            break

    # ``@register_adapter`` is the project's own registry hook. Trust it only
    # when imported from picard.registry and not redefined in this file.
    from_registry = {
        (a.asname or a.name)
        for n in tree.body
        if isinstance(n, ast.ImportFrom) and n.module == "picard.registry"
        for a in n.names
        if a.name == "register_adapter"
    }
    defined_here = {
        n.name for n in tree.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    } | {
        t.id for n in tree.body if isinstance(n, ast.Assign)
        for t in n.targets if isinstance(t, ast.Name)
    }
    problems += _import_time_problems(tree.body, extra=frozenset(from_registry - defined_here))
    return problems


# --------------------------------------------------------------------------- #
# File writing                                                                 #
# --------------------------------------------------------------------------- #

def _derive_filename(code: str) -> str:
    """Derive the adapter filename from _NAME in the code."""
    m = re.search(r'^_NAME\s*=\s*["\']([^"\']+)["\']', code, re.M)
    if m:
        slug = m.group(1).replace("-", "_").replace(" ", "_").lower()
        return slug + "_adapter.py"
    # Fall back to class name
    m = re.search(r"^class (\w+)\(Adapter\)", code, re.M)
    if m:
        name = re.sub(r"(?<!^)(?=[A-Z])", "_", m.group(1)).lower()
        return name + ".py"
    return "generated_adapter.py"


def write_adapter_file(code: str, output_dir: Path, filename: str | None = None) -> Path:
    """Write the adapter code to a file and return its path."""
    output_dir.mkdir(parents=True, exist_ok=True)
    fname = filename or _derive_filename(code)
    out_path = output_dir / fname
    out_path.write_text(code, encoding="utf-8")
    return out_path


# --------------------------------------------------------------------------- #
# Main entry point                                                             #
# --------------------------------------------------------------------------- #

async def run_wizard(
    url: str,
    output_dir: Path = _ADAPTERS_DIR,
    filename: str | None = None,
    dry_run: bool = False,
) -> tuple[Path | None, list[str], str]:
    """
    Fetch an API spec or docs page and generate a PICARD adapter.

    Returns (output_path, problems, code).
    output_path is None for dry_run or on validation failure.
    problems is empty on success.
    code is always the generated source (empty string on generation failure).
    """
    # 1. Fetch
    content_type, text = await fetch_content(url)

    # 2. Detect type
    spec_type = detect_spec_type(url, content_type, text)

    # 3. Generate
    if spec_type == "openapi":
        code = generate_from_openapi(url, text)
    else:
        code = await generate_via_llm(url, text, spec_type)

    # 4. Validate
    problems = validate_adapter_code(code)
    if problems:
        return None, problems, code

    # 5. Write
    if not dry_run:
        out_path = write_adapter_file(code, output_dir, filename)
        return out_path, [], code
    else:
        return None, [], code


def wizard_info(url: str, content_type: str, text: str) -> dict:
    """Return metadata about a spec without generating code (for display)."""
    spec_type = detect_spec_type(url, content_type, text)
    info: dict[str, Any] = {"spec_type": spec_type, "url": url}
    if spec_type == "openapi":
        try:
            parsed = _parse_openapi_spec(text)
            info.update({
                "title": parsed["title"],
                "version": parsed["version"],
                "base_url": parsed["base_url"],
                "auth_type": parsed["auth_type"],
                "rate_limit": parsed["rate_limit"],
            })
        except Exception as e:
            info["parse_error"] = str(e)
    return info
