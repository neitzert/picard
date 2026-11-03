"""Web UI — local dashboard for PICARD configuration and management.

Serves a single-page app at http://localhost:8471 that provides:
  - Adapter registry browser with credential configuration
  - RAID pool management
  - Mount-point (virtual path) overview
  - Live config.toml editing
"""

from __future__ import annotations

import asyncio
import hmac
import importlib
import inspect
import json
import logging
import os
import re
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from pydantic import BaseModel

from picard.adapters.base import Adapter
from picard.config import (
    DEFAULT_CONFIG_PATH,
    VALID_BLOCK_KDF,
    VALID_RM_MODES,
    AdapterEntry,
    PicardConfig,
    ScatterProfile,
    block_kdf_per_file,
    orchestrator_options,
    rm_mode_setting,
    init_config,
    load_config,
    mask_secrets,
)
from picard.index import Index
from picard.orchestrator import Orchestrator
from picard.raid import RaidLevel
from picard.registry import get_adapter_class, list_adapter_types


@asynccontextmanager
async def _lifespan(application: FastAPI):
    yield
    if _orch:
        await _orch.close()
    if _index:
        _index.close()
    if _fallback_index:
        _fallback_index.close()


app = FastAPI(title="PICARD", docs_url=None, redoc_url=None, lifespan=_lifespan)

_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def _origin_ok(value: str) -> bool:
    """True for an http Origin/Referer whose host is exactly a loopback name.

    A prefix test would accept http://localhost.evil.com.
    """
    try:
        parsed = urlparse(value)
    except ValueError:
        return False
    return parsed.scheme == "http" and (parsed.hostname or "") in _LOCAL_HOSTS


_MAX_UPLOAD_BYTES = 100 * 1024 * 1024  # 100 MiB

# Scripts run only with this response's nonce: there are no inline event handlers
# (ui.html dispatches data-on-* attributes) and an injected <script> without the
# nonce does not execute. Stylesheets need the nonce too, so an injected <style> or
# <link> is refused; only style="" attributes stay allowed (style-src-attr), because
# the page has 300+ of them and an attribute cannot select other elements.
_CSP = (
    "default-src 'self'; "
    "script-src 'nonce-{nonce}'; "
    "style-src 'nonce-{nonce}'; "
    "style-src-attr 'unsafe-inline'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "base-uri 'none'; "
    "form-action 'self'; "
    "object-src 'none'; "
    "frame-ancestors 'none'"
)

# --- Authentication ---------------------------------------------------------
# The dashboard can write adapter code, launch a configured binary and set
# credentials, so it must not trust "came from loopback". `picard web` prints
# a URL carrying a random token; opening it sets an HttpOnly SameSite=Strict
# cookie, and every other request needs that cookie (or the token as a header).

_AUTH_COOKIE = "picard_session"
_AUTH_TOKEN = os.environ.get("PICARD_WEB_TOKEN") or secrets.token_urlsafe(32)
# Starlette's in-process TestClient reports the host "testclient"; it is exempt
# from the network checks below so unit tests need no cookies or Host headers.


def login_url(host: str = "127.0.0.1", port: int = 8471) -> str:
    return f"http://{host}:{port}/?token={_AUTH_TOKEN}"


def _token_ok(candidate: str) -> bool:
    return bool(candidate) and hmac.compare_digest(
        candidate.encode("utf-8"), _AUTH_TOKEN.encode("utf-8")
    )


def _authorized(request: Request) -> bool:
    if _token_ok(request.cookies.get(_AUTH_COOKIE, "")):
        return True
    if _token_ok(request.headers.get("x-picard-token", "")):
        return True
    auth = request.headers.get("authorization", "")
    return auth.lower().startswith("bearer ") and _token_ok(auth[7:].strip())


def _add_security_headers(response, nonce: str):
    response.headers["Content-Security-Policy"] = _CSP.replace("{nonce}", nonce)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.middleware("http")
async def _security_middleware(request: Request, call_next):
    nonce = secrets.token_urlsafe(16)  # fresh for every response
    request.state.csp_nonce = nonce
    client = request.client
    if client is None or client.host not in ("127.0.0.1", "::1", "testclient"):
        return JSONResponse(status_code=403, content={"error": "local access only"})
    enforce = client.host != "testclient"
    if enforce:
        # Reject DNS-rebinding: a page on evil.example rebound to 127.0.0.1
        # arrives from a loopback client but carries its own Host header.
        raw_host = request.headers.get("host", "")
        hostname = raw_host.rsplit(":", 1)[0] if not raw_host.endswith("]") else raw_host
        if hostname.strip("[]") not in _LOCAL_HOSTS:
            return JSONResponse(status_code=403, content={"error": "invalid Host header"})
        # Browsers label cross-site requests; refuse them for every method.
        if request.headers.get("sec-fetch-site", "") == "cross-site":
            return JSONResponse(status_code=403, content={"error": "cross-site request rejected"})
        if request.method in ("POST", "PUT", "DELETE", "PATCH"):
            check_value = request.headers.get("origin", "") or request.headers.get("referer", "")
            if not check_value or not _origin_ok(check_value):
                return JSONResponse(status_code=403, content={"error": "CSRF rejected"})
        if (
            request.method == "GET"
            and request.url.path == "/"
            and _token_ok(request.query_params.get("token", ""))
        ):
            resp = RedirectResponse("/", status_code=303)
            resp.set_cookie(
                _AUTH_COOKIE, _AUTH_TOKEN, httponly=True, samesite="strict", path="/",
            )
            return _add_security_headers(resp, nonce)
        if not _authorized(request):
            if request.url.path.startswith("/api/"):
                return JSONResponse(status_code=401, content={"error": "authentication required"})
            return PlainTextResponse(
                "Authentication required. Open the URL printed by `picard web`.",
                status_code=401,
            )
    return _add_security_headers(await call_next(request), nonce)


_UI_HTML = (Path(__file__).parent / "ui.html").read_text(encoding="utf-8")

_orch: Orchestrator | None = None
_index: Index | None = None
_fallback_index: Index | None = None


def _set_state(orch: Orchestrator | None, index: Index | None) -> None:
    global _orch, _index
    _orch = orch
    _index = index


def _ensure_index() -> Index:
    global _fallback_index
    if _index is not None:
        return _index
    if _fallback_index is not None:
        return _fallback_index
    cfg = load_config()
    db_path = cfg.index_db
    if db_path.startswith("~"):
        db_path = str(Path(db_path).expanduser())
    pp = os.environ.get("PICARD_INDEX_PASSPHRASE") or None
    _fallback_index = Index(db_path, passphrase=pp)
    return _fallback_index


# ── models ────────────────────────────────────────────────────────────────

_VALID_BROWSER_MODES = {"api", "headless", "headed"}


class AdapterConfigRequest(BaseModel):
    name: str
    type: str
    enabled: bool = True
    params: dict[str, Any] = {}
    tor_proxy: bool = False
    browser_mode: str = "api"

    def model_post_init(self, __context: Any) -> None:
        if self.browser_mode not in _VALID_BROWSER_MODES:
            raise ValueError(
                f"browser_mode must be one of {_VALID_BROWSER_MODES}"
            )


class RaidPoolRequest(BaseModel):
    name: str
    level: str = "raid0"
    adapter_names: list[str] = []
    mirror_count: int = 2


class CredentialRequest(BaseModel):
    adapter_name: str
    param_name: str
    value: str


# ── API routes ────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return _UI_HTML.replace("__CSP_NONCE__", request.state.csp_nonce)


_registry_cache: list[dict] | None = None


@app.get("/api/adapters/registry")
async def list_registry():
    """All known adapter types with their constructor signatures."""
    global _registry_cache
    if _registry_cache is not None:
        return _registry_cache
    result = []
    for type_name in list_adapter_types():
        try:
            cls = get_adapter_class(type_name)
            sig = inspect.signature(cls.__init__)
            params = []
            for pname, p in sig.parameters.items():
                if pname == "self":
                    continue
                if p.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
                    continue
                annotation = ""
                if p.annotation is not inspect.Parameter.empty:
                    annotation = getattr(p.annotation, "__name__", str(p.annotation))
                params.append({
                    "name": pname,
                    "required": p.default is inspect.Parameter.empty,
                    "default": None if p.default is inspect.Parameter.empty else repr(p.default),
                    "annotation": annotation,
                    "is_credential": _is_credential_param(pname),
                })
            result.append({
                "type": type_name,
                "class": cls.__name__,
                "params": params,
                "category": _categorize_adapter(type_name),
            })
        except Exception:
            result.append({"type": type_name, "class": "?", "params": [], "category": "unknown"})
    _registry_cache = result
    return result


@app.get("/api/adapters/configured")
async def list_configured():
    """Adapters currently in config.toml."""
    cfg = load_config()
    return [
        {
            "name": e.name,
            "type": e.type,
            "enabled": e.enabled,
            "params": mask_secrets(e.params),
            "tor_proxy": getattr(e, "tor_proxy", False),
            "browser_mode": getattr(e, "browser_mode", "api"),
        }
        for e in cfg.adapters
    ]


@app.post("/api/adapters/configure")
async def configure_adapter(req: AdapterConfigRequest):
    """Add or update an adapter in config.toml."""
    cfg = load_config()
    existing = next((e for e in cfg.adapters if e.name == req.name), None)
    if existing:
        existing.type = req.type
        existing.enabled = req.enabled
        # Preserve keyring references: if a sent param value is '***' it is a
        # masked placeholder from the UI -- keep the stored keyring: reference.
        if req.params and existing.params:
            merged = dict(existing.params)
            for k, v in req.params.items():
                if v != "***":
                    merged[k] = v
            existing.params = merged
        else:
            existing.params = req.params
        existing.tor_proxy = req.tor_proxy
        existing.browser_mode = req.browser_mode
    else:
        cfg.adapters.append(AdapterEntry(
            name=req.name,
            type=req.type,
            enabled=req.enabled,
            params=req.params,
            tor_proxy=req.tor_proxy,
            browser_mode=req.browser_mode,
        ))
    _save_config(cfg)
    return {"status": "ok", "adapter": req.name}


@app.delete("/api/adapters/{name}")
async def remove_adapter(name: str):
    """Remove an adapter from config.toml."""
    cfg = load_config()
    cfg.adapters = [e for e in cfg.adapters if e.name != name]
    _save_config(cfg)
    return {"status": "ok"}


@app.post("/api/adapters/{name}/toggle")
async def toggle_adapter(name: str):
    """Enable/disable an adapter."""
    cfg = load_config()
    entry = next((e for e in cfg.adapters if e.name == name), None)
    if not entry:
        raise HTTPException(404, f"adapter not found: {name}")
    entry.enabled = not entry.enabled
    _save_config(cfg)
    return {"status": "ok", "enabled": entry.enabled}


@app.post("/api/credentials")
async def set_credential(req: CredentialRequest):
    """Store a credential in the OS keyring."""
    try:
        import keyring
        service = f"picard/{req.adapter_name}"
        keyring.set_password(service, req.param_name, req.value)
        cfg = load_config()
        for entry in cfg.adapters:
            if entry.name == req.adapter_name:
                entry.params[req.param_name] = f"keyring:{service}/{req.param_name}"
                break
        _save_config(cfg)
        return {"status": "ok", "ref": f"keyring:{service}/{req.param_name}"}
    except ImportError:
        raise HTTPException(500, "keyring module not installed")
    except Exception as e:
        raise HTTPException(500, str(e))


@app.get("/api/config")
async def get_config():
    """Return the current configuration."""
    cfg = load_config()
    return {
        "index_db": cfg.index_db,
        "block_size": cfg.block_size,
        "block_kdf": cfg.block_kdf,
        "rm_mode": cfg.rm_mode,
        "adapters": [
            {
                "name": e.name,
                "type": e.type,
                "enabled": e.enabled,
                "params": mask_secrets(e.params),
            }
            for e in cfg.adapters
        ],
        "config_path": str(DEFAULT_CONFIG_PATH),
        "config_exists": DEFAULT_CONFIG_PATH.is_file(),
    }


_CONFIG_ALLOWED_KEYS = {"block_size", "index_db", "block_kdf", "rm_mode"}


@app.post("/api/config")
async def update_config(data: dict[str, Any]):
    """Update general configuration."""
    unknown = set(data.keys()) - _CONFIG_ALLOWED_KEYS
    if unknown:
        raise HTTPException(400, f"unknown config keys: {unknown}")
    cfg = load_config()
    if "block_size" in data:
        try:
            block_size = int(data["block_size"])
        except (TypeError, ValueError):
            raise HTTPException(400, "block_size must be an integer")
        # load_config refuses anything outside this range, so saving it would break the config
        if not 1024 <= block_size <= 64 * 1024 * 1024:
            raise HTTPException(400, "block_size must be between 1024 and 67108864")
        cfg.block_size = block_size
    if "block_kdf" in data:
        if not isinstance(data["block_kdf"], str) or data["block_kdf"] not in VALID_BLOCK_KDF:
            raise HTTPException(400, f"block_kdf must be one of {sorted(VALID_BLOCK_KDF)}")
        cfg.block_kdf = data["block_kdf"]
    if "rm_mode" in data:
        if not isinstance(data["rm_mode"], str) or data["rm_mode"] not in VALID_RM_MODES:
            raise HTTPException(400, f"rm_mode must be one of {sorted(VALID_RM_MODES)}")
        cfg.rm_mode = data["rm_mode"]
    if "index_db" in data:
        val = str(data["index_db"])
        if ".." in val or (os.path.isabs(val) and not val.startswith("~")):
            raise HTTPException(400, "index_db must be a relative or ~-prefixed path")
        cfg.index_db = val
    _save_config(cfg)
    if _orch is not None:
        # applies to later operations at once, no restart needed
        _orch.configure(
            block_size=cfg.block_size,
            per_file_kdf=block_kdf_per_file(cfg),
            rm_mode=rm_mode_setting(cfg),
        )
    return {"status": "ok"}


@app.post("/api/config/init")
async def init_config_endpoint():
    """Create default config.toml."""
    try:
        path = init_config()
        return {"status": "ok", "path": str(path)}
    except FileExistsError:
        raise HTTPException(409, "config already exists")


@app.get("/api/raid/levels")
async def raid_levels():
    """Available RAID levels and their requirements."""
    return [
        {"level": "raid0", "name": "RAID 0 (Striping)", "min_adapters": 2,
         "description": "Round-robin striping. Maximum throughput, no redundancy."},
        {"level": "raid1", "name": "RAID 1 (Mirroring)", "min_adapters": 2,
         "description": "Write to all adapters. Full redundancy, N× storage."},
        {"level": "raid5", "name": "RAID 5 (Parity)", "min_adapters": 3,
         "description": "Striping with single parity. Survives one adapter failure."},
        {"level": "raid10", "name": "RAID 10 (Striped Mirrors)", "min_adapters": 4,
         "description": "Mirror groups, striped across groups. Requires even count."},
    ]


@app.post("/api/scatter/save")
async def save_scatter_profile(body: dict):
    """Save or update a named scatter profile in config.toml."""
    name = body.get("name", "default")
    raid_level = body.get("raid_level", "raid0")
    adapter_names = body.get("adapter_names", [])
    mirror_count = int(body.get("mirror_count", 2))
    cfg = load_config()
    cfg.scatter_profiles = [p for p in cfg.scatter_profiles if p.name != name]
    cfg.scatter_profiles.append(ScatterProfile(
        name=name,
        raid_level=raid_level,
        adapter_names=adapter_names,
        mirror_count=mirror_count,
    ))
    _save_config(cfg)
    return {"status": "ok", "name": name}


@app.get("/api/scatter/profiles")
async def scatter_profiles():
    """Available scatter profiles (built-in + custom from config)."""
    from picard.scatter import list_profiles

    cfg = load_config()
    profiles = list_profiles(cfg.scatter_profiles)
    return [
        {
            "name": p.name,
            "raid_level": p.raid_level,
            "mirror_count": p.mirror_count,
            "adapter_tags": p.adapter_tags,
            "adapter_names": p.adapter_names,
            "min_adapters": p.min_adapters,
            "description": p.description,
        }
        for p in profiles
    ]


@app.get("/api/files")
async def list_files():
    """List all stored virtual paths with metadata."""
    cfg = load_config()
    db_path = cfg.index_db
    if db_path.startswith("~"):
        db_path = str(Path(db_path).expanduser())
    if not Path(db_path).is_file():
        return []
    try:
        idx = _ensure_index()
        return idx.list_file_summaries()
    except Exception as e:
        raise HTTPException(500, str(e))


@app.get("/api/stats")
async def system_stats():
    """System-wide stats."""
    types = list_adapter_types()
    cfg = load_config()
    configured = len(cfg.adapters)
    enabled = sum(1 for e in cfg.adapters if e.enabled)

    categories: dict[str, int] = {}
    for t in types:
        cat = _categorize_adapter(t)
        categories[cat] = categories.get(cat, 0) + 1

    return {
        "total_adapters": len(types),
        "configured_adapters": configured,
        "enabled_adapters": enabled,
        "categories": categories,
        "block_size": cfg.block_size,
        "config_path": str(DEFAULT_CONFIG_PATH),
    }


# ── filesystem API ────────────────────────────────────────────────────────


@app.get("/api/fs/tree")
async def fs_tree(path: str = "/"):
    if _orch is None:
        raise HTTPException(503, "orchestrator not initialized")
    return await _orch.tree(path)


@app.get("/api/fs/ls")
async def fs_ls(path: str = ""):
    idx = _ensure_index()
    if path:
        return idx.list_children_with_metadata(path)
    return idx.list_file_summaries()


@app.get("/api/fs/stat")
async def fs_stat(path: str):
    idx = _ensure_index()
    m = idx.get_manifest_by_path(path)
    if m is None:
        raise HTTPException(404, f"not found: {path}")
    return {
        "path": m.path,
        "type": m.file_type,
        "size": m.original_size,
        "mode": m.mode,
        "mtime": m.mtime,
        "ctime": m.ctime,
        "atime": m.atime,
        "uid": m.uid,
        "gid": m.gid,
        "version": m.version,
        "nlink": m.nlink,
        "symlink_target": m.symlink_target,
        "manifest_id": m.manifest_id,
        "plaintext_hash": m.plaintext_hash,
        "block_size": m.block_size,
        "total_blocks": m.total_blocks,
        "parent_path": m.parent_path,
    }


@app.get("/api/fs/versions")
async def fs_versions(path: str):
    idx = _ensure_index()
    return idx.list_versions(path)


@app.post("/api/fs/mkdir")
async def fs_mkdir(body: dict):
    if _orch is None:
        raise HTTPException(503, "orchestrator not initialized")
    path = body.get("path", "")
    parents = body.get("parents", False)
    if not path:
        raise HTTPException(400, "path required")
    m = await _orch.mkdir(path, parents=parents)
    return {"path": m.path, "manifest_id": m.manifest_id}


@app.delete("/api/fs/rm")
async def fs_rm(path: str, mode: str | None = None):
    if _orch is None:
        raise HTTPException(503, "orchestrator not initialized")
    if mode is not None and mode not in VALID_RM_MODES:
        raise HTTPException(400, f"mode must be one of {sorted(VALID_RM_MODES)}")
    try:
        result = await _orch.rm(path, mode=mode)
    except OSError as e:
        raise HTTPException(409, str(e))
    effective = mode or _orch.rm_mode
    return {"deleted": result, "path": path,
            "mode": effective if isinstance(effective, str) else None}


@app.get("/api/fs/deleted")
async def fs_deleted():
    """Files hidden by a deletion marker (rm_mode = tombstone) that can still be restored."""
    if _orch is None:
        raise HTTPException(503, "orchestrator not initialized")
    return await _orch.deleted()


@app.post("/api/fs/undelete")
async def fs_undelete(body: dict):
    if _orch is None:
        raise HTTPException(503, "orchestrator not initialized")
    path = body.get("path", "")
    if not path:
        raise HTTPException(400, "path required")
    try:
        m = await _orch.undelete(path)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e))
    except FileExistsError as e:
        raise HTTPException(409, str(e))
    return {"path": m.path, "version": m.version}


@app.delete("/api/fs/purge")
async def fs_purge(path: str):
    """Permanently delete a path with all its versions and free the space."""
    if _orch is None:
        raise HTTPException(503, "orchestrator not initialized")
    try:
        result = await _orch.purge(path)
    except OSError as e:
        raise HTTPException(409, str(e))
    if not result:
        raise HTTPException(404, f"nothing to purge at {path}")
    return {"purged": True, "path": path}


@app.post("/api/fs/write")
async def fs_write(file: UploadFile = File(...), path: str = Form("/")):
    if _orch is None:
        raise HTTPException(503, "orchestrator not initialized")
    passphrase = os.environ.get("PICARD_PASSPHRASE")
    if not passphrase:
        raise HTTPException(500, "PICARD_PASSPHRASE env var not set")
    data = await file.read(_MAX_UPLOAD_BYTES + 1)
    if len(data) > _MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"file exceeds {_MAX_UPLOAD_BYTES // (1024*1024)} MiB limit")
    if not data:
        raise HTTPException(400, "empty file")
    filename = file.filename or "upload"
    full_path = path.rstrip("/") + "/" + filename if path != "/" else "/" + filename
    manifest = await _orch.put(full_path, data, passphrase)
    return {
        "path": manifest.path,
        "manifest_id": manifest.manifest_id,
        "size": manifest.original_size,
        "blocks": manifest.total_blocks,
    }


# ── health API ───────────────────────────────────────────────────────────


@app.get("/api/health")
async def storage_health():
    cfg = load_config()
    results: list[dict] = []
    check_tasks: list[tuple[int, Any, bool]] = []

    for i, entry in enumerate(cfg.adapters):
        status = {"name": entry.name, "type": entry.type, "enabled": entry.enabled}
        if not entry.enabled:
            status.update({"status": "disabled", "latency_ms": None, "error": None})
        results.append(status)
        if not entry.enabled:
            continue
        try:
            if _orch is not None:
                adapter = _orch._adapter_map.get(entry.name)
            else:
                adapter = None
            if adapter is None:
                from picard.config import resolve_params
                from picard.registry import instantiate
                params = resolve_params(entry.params)
                adapter = instantiate(entry.type, **params)
                needs_close = True
            else:
                needs_close = False
            check_tasks.append((i, adapter, needs_close))
        except Exception as e:
            results[i].update({"status": "error", "latency_ms": None, "error": str(e)})

    async def _check(idx: int, adapter: Any, needs_close: bool) -> None:
        try:
            t0 = time.monotonic()
            ok = await asyncio.wait_for(adapter.health_check(), timeout=10.0)
            latency = (time.monotonic() - t0) * 1000
            if needs_close:
                await adapter.close()
            results[idx].update({
                "status": "healthy" if ok else "degraded",
                "latency_ms": round(latency, 1),
                "error": None,
            })
        except Exception as e:
            results[idx].update({"status": "error", "latency_ms": None, "error": str(e)})

    if check_tasks:
        await asyncio.gather(*(_check(i, a, nc) for i, a, nc in check_tasks))

    total = len(results)
    healthy = sum(1 for r in results if r["status"] == "healthy")
    errors = sum(1 for r in results if r["status"] == "error")
    disabled = sum(1 for r in results if r["status"] == "disabled")
    return {
        "adapters": results,
        "summary": {
            "total": total,
            "healthy": healthy,
            "errors": errors,
            "disabled": disabled,
        },
    }


# ── peers API ─────────────────────────────────────────────────────────────


@app.get("/api/peers")
async def api_list_peers():
    idx = _ensure_index()
    from picard.peer import PeerRegistry
    registry = PeerRegistry(idx.connection)
    peers = registry.list_peers()
    return [
        {"url": p.url, "adapters": p.adapters, "status": p.status, "last_seen": p.last_seen}
        for p in peers
    ]


@app.post("/api/peers")
async def api_add_peer(body: dict):
    idx = _ensure_index()
    from picard.peer import PeerRegistry
    url = body.get("url", "")
    if not url:
        raise HTTPException(400, "url required")
    registry = PeerRegistry(idx.connection)
    registry.add(url, body.get("adapters", []))
    return {"added": url}


@app.delete("/api/peers")
async def api_remove_peer(url: str):
    idx = _ensure_index()
    from picard.peer import PeerRegistry
    registry = PeerRegistry(idx.connection)
    result = registry.remove(url)
    return {"removed": result, "url": url}


# ── journal API ───────────────────────────────────────────────────────────


@app.get("/api/journal")
async def journal_status():
    idx = _ensure_index()
    from picard.journal import Journal
    journal = Journal(idx.connection, write_lock=idx.write_lock)
    entries = journal.get_incomplete()
    return [
        {
            "journal_id": e.journal_id,
            "operation": e.operation,
            "path": e.path,
            "state": e.state.value,
            "created_at": e.created_at,
        }
        for e in entries
    ]


@app.post("/api/recover")
async def run_recover():
    if _orch is None:
        raise HTTPException(503, "orchestrator not initialized")
    result = await _orch.recover()
    return result


# ── wizard ────────────────────────────────────────────────────────────────

class WizardRequest(BaseModel):
    url: str
    dry_run: bool = False
    filename: str = ""


@app.post("/api/wizard")
async def api_wizard(req: WizardRequest):
    """Generate a PICARD adapter from an API spec URL or docs page."""
    try:
        from picard.wizard import run_wizard
        from pathlib import Path as _Path
        out_path, problems, code = await run_wizard(
            req.url,
            dry_run=req.dry_run,
            filename=req.filename or None,
        )
    except RuntimeError as e:
        raise HTTPException(422, detail=str(e))
    except Exception as e:
        raise HTTPException(500, detail=str(e))
    if problems:
        raise HTTPException(422, detail={"problems": problems, "code": code})
    result: dict = {"code": code}
    if out_path:
        result["path"] = str(out_path)
        result["filename"] = out_path.name
    return result


@app.post("/api/wizard/save")
async def api_wizard_save(request: Request):
    """Write already-generated adapter code to disk without re-running the LLM."""
    data = await request.json()
    code = str(data.get("code", "")).strip()
    filename = str(data.get("filename", "")).strip()
    if not code:
        raise HTTPException(status_code=400, detail="code is required")
    if not filename:
        raise HTTPException(status_code=400, detail="filename is required")
    import re as _re
    from pathlib import Path as _Path
    if not _re.match(r'^[a-zA-Z0-9_\-]+\.py$', filename):
        raise HTTPException(status_code=400, detail="invalid filename")
    if len(code) > 256 * 1024:
        raise HTTPException(status_code=413, detail="code too large")
    from picard.wizard import validate_adapter_code
    problems = validate_adapter_code(code)
    if problems:
        raise HTTPException(status_code=422, detail={"problems": problems})
    adapters_dir = _Path(__file__).parent / "adapters"
    # Never replace an existing module: that would let one request swap out
    # base.py, __init__.py or a working adapter for arbitrary code.
    taken = {p.name.lower() for p in adapters_dir.iterdir()}
    if filename.lower() in taken or filename.startswith("__"):
        raise HTTPException(
            status_code=409,
            detail=f"{filename} already exists; choose a new filename",
        )
    out_path = adapters_dir / filename
    out_path.write_text(code, encoding="utf-8")
    return {"path": str(out_path), "filename": filename}


@app.get("/api/adapters/docs-status")
async def adapter_docs_status(top_n: int = 20):
    """Return count and top families of adapters missing _API_DOCS_URL."""
    import os as _os
    from collections import defaultdict as _dd
    from pathlib import Path as _Path
    adapters_dir = _Path(__file__).parent / "adapters"
    needs_work: list[str] = []
    families: dict = _dd(list)
    for f in sorted(_os.listdir(adapters_dir)):
        if not f.endswith(".py") or f.startswith("__") or f == "base.py":
            continue
        try:
            src = open(adapters_dir / f, encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        if "_API_DOCS_URL" not in src:
            needs_work.append(f)
            families[f.split("_")[0]].append(f)
    top = sorted(families.items(), key=lambda x: -len(x[1]))[:top_n]
    return {
        "total_missing": len(needs_work),
        "top_families": [{"family": k, "count": len(v), "example": v[0]} for k, v in top],
    }


@app.post("/api/adapters/check-docs")
async def adapter_check_docs(request: Request):
    """Check adapter docs for content changes since _API_DOCS_HASH was stored."""
    try:
        data = await request.json()
    except Exception:
        data = {}
    adapter_name = data.get("adapter_name") or None
    check_all = bool(data.get("check_all", False))
    if not adapter_name and not check_all:
        from fastapi.responses import JSONResponse as _JR
        return _JR({"error": "provide adapter_name or check_all=true"}, status_code=400)
    from picard.adapter_docs_checker import check_adapters
    from pathlib import Path as _Path
    from fastapi.responses import JSONResponse as _JR
    adapters_dir = _Path(__file__).parent / "adapters"
    names = [adapter_name] if adapter_name else None
    results = await check_adapters(adapters_dir, names=names)
    summary = {
        "changed": [r for r in results if r["status"] == "changed"],
        "new": [r for r in results if r["status"] == "new"],
        "fetch_error": [r for r in results if r["status"] == "fetch_error"],
        "unchanged": sum(1 for r in results if r["status"] == "unchanged"),
        "no_url": sum(1 for r in results if r["status"] == "no_url"),
    }
    return _JR(summary)


@app.get("/api/wizard/llm-config")
async def wizard_llm_config():
    """Return current LLM config (URL and model; key presence only, never the value)."""
    from picard.wizard import llm_config, _DEFAULT_LLM_URL, _DEFAULT_LLM_MODEL
    url, key, model = llm_config()
    return {
        "url": url,
        "model": model,
        "key_set": bool(key),
        "is_local": not url.startswith("https://api.openai.com") and not url.startswith("https://api.anthropic.com"),
        "default_url": _DEFAULT_LLM_URL,
        "default_model": _DEFAULT_LLM_MODEL,
    }


# ── LLM config persistence ─────────────────────────────────────────────────

_LLM_CONFIG_PATH = Path.home() / ".picard" / "picard.toml"


def _read_llm_from_toml() -> dict:
    """Read [llm] section from ~/.picard/picard.toml if it exists."""
    import tomllib
    if not _LLM_CONFIG_PATH.exists():
        return {}
    try:
        with open(_LLM_CONFIG_PATH, "rb") as f:
            data = tomllib.load(f)
        return data.get("llm", {})
    except Exception:
        return {}


def _write_llm_to_toml(url: str, key: str, model: str) -> None:
    """Write [llm] section to ~/.picard/picard.toml, preserving other sections."""
    import re as _re
    _LLM_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    text = _LLM_CONFIG_PATH.read_text(encoding="utf-8") if _LLM_CONFIG_PATH.exists() else ""
    # Remove existing [llm] section (everything from [llm] to the next section or EOF)
    text = _re.sub(r'\[llm\][^\[]*', '', text, flags=_re.S).strip()
    escaped_url = url.replace('"', '\\"')
    escaped_key = key.replace('"', '\\"')
    escaped_model = model.replace('"', '\\"')
    llm_block = f'\n\n[llm]\nurl = "{escaped_url}"\nkey = "{escaped_key}"\nmodel = "{escaped_model}"\n'
    _LLM_CONFIG_PATH.write_text(text + llm_block, encoding="utf-8")


@app.get("/api/llm/config")
async def get_llm_config():
    """Return current LLM config with masked key and config source."""
    from picard.wizard import _DEFAULT_LLM_URL, _DEFAULT_LLM_MODEL
    toml_llm = _read_llm_from_toml()

    if toml_llm:
        url = toml_llm.get("url", _DEFAULT_LLM_URL)
        key = toml_llm.get("key", "")
        model = toml_llm.get("model", _DEFAULT_LLM_MODEL)
        source = "config"
    elif os.environ.get("PICARD_LLM_URL") or os.environ.get("PICARD_LLM_KEY"):
        url = os.environ.get("PICARD_LLM_URL", _DEFAULT_LLM_URL)
        key = os.environ.get("PICARD_LLM_KEY", os.environ.get("OPENAI_API_KEY", ""))
        model = os.environ.get("PICARD_LLM_MODEL", _DEFAULT_LLM_MODEL)
        source = "env"
    else:
        url = _DEFAULT_LLM_URL
        key = ""
        model = _DEFAULT_LLM_MODEL
        source = "default"

    masked_key = ""
    if key:
        if len(key) > 8:
            masked_key = key[:4] + "..." + key[-4:]
        else:
            masked_key = "***"

    return JSONResponse({
        "url": url,
        "key_masked": masked_key,
        "key_set": bool(key),
        "model": model,
        "source": source,
    })


@app.post("/api/llm/config")
async def save_llm_config(request: Request):
    """Save LLM configuration to ~/.picard/picard.toml [llm] section."""
    data = await request.json()
    url = str(data.get("url", "")).strip()
    key = str(data.get("key", "")).strip()
    model = str(data.get("model", "")).strip()
    if not url:
        raise HTTPException(status_code=400, detail="url is required")
    if not model:
        from picard.wizard import _DEFAULT_LLM_MODEL
        model = _DEFAULT_LLM_MODEL
    # If key is masked placeholder or empty sentinel, preserve existing key
    if not key or key in ("***", "__UNCHANGED__") or (key.endswith("...") and len(key) < 20):
        existing = _read_llm_from_toml()
        if not existing:
            existing_key = os.environ.get("PICARD_LLM_KEY", os.environ.get("OPENAI_API_KEY", ""))
        else:
            existing_key = existing.get("key", "")
        key = existing_key
    _write_llm_to_toml(url, key, model)
    # Reload env vars so current process picks up changes immediately
    os.environ["PICARD_LLM_URL"] = url
    if key:
        os.environ["PICARD_LLM_KEY"] = key
    os.environ["PICARD_LLM_MODEL"] = model
    return JSONResponse({"status": "saved"})


@app.get("/api/llm/models")
async def llm_models_proxy(request: Request, url: str):
    """Proxy a /models request to any OpenAI-compatible LLM endpoint.

    The browser cannot call external URLs directly (CSP: connect-src 'self'),
    so this endpoint does the fetch server-side and returns the model list.
    """
    import httpx

    # The key travels in a header, not the query string, so it stays out of
    # access logs and browser history.
    key = request.headers.get("x-llm-key", "")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username:
        raise HTTPException(status_code=400, detail="url must be http(s) without credentials")
    base = url.rstrip("/")
    models_url = base + "/models"
    headers: dict[str, str] = {}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
            r = await client.get(models_url, headers=headers)
        r.raise_for_status()
        if len(r.content) > 1024 * 1024:
            raise HTTPException(status_code=502, detail="response too large")
        return JSONResponse(r.json())
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=exc.response.status_code, detail=str(exc))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


_ENV_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")
_env_names_cache: frozenset[str] | None = None


def _known_env_names() -> frozenset[str]:
    """Env vars the adapters declare (e.g. _TOKEN_ENV); the only ones settable."""
    global _env_names_cache
    if _env_names_cache is None:
        pat = re.compile(r'^_[A-Z_]*ENV\s*=\s*"([A-Z][A-Z0-9_]+)"', re.M)
        names: set[str] = set()
        for f in (Path(__file__).parent / "adapters").glob("*.py"):
            try:
                names.update(pat.findall(f.read_text(encoding="utf-8", errors="ignore")))
            except OSError:
                continue
        _env_names_cache = frozenset(names)
    return _env_names_cache


@app.post("/api/credentials/env")
async def save_env_credential(request: Request):
    """Save an adapter env var to ~/.picard/picard.toml [env] section and current process env."""
    import re as _re
    data = await request.json()
    name = str(data.get("name", "")).strip()
    value = str(data.get("value", "")).strip()
    if not name:
        raise HTTPException(status_code=400, detail="name is required")
    if not value:
        raise HTTPException(status_code=400, detail="value is required")
    # The name becomes a TOML key and an os.environ entry. Accept only the
    # variables adapters declare, never PATH, PYTHONPATH, LD_PRELOAD and the like.
    if not _ENV_NAME_RE.match(name) or name not in _known_env_names():
        raise HTTPException(status_code=400, detail="unknown environment variable name")
    if len(value) > 4096 or any(c in value for c in "\r\n\x00"):
        raise HTTPException(status_code=400, detail="invalid value")
    _LLM_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    text = _LLM_CONFIG_PATH.read_text(encoding="utf-8") if _LLM_CONFIG_PATH.exists() else ""
    # Remove existing entry for this key in [env] section
    # Strategy: parse simply -- replace key line if [env] exists, else append block
    esc_val = json.dumps(value)[1:-1]  # JSON escaping is valid TOML
    if '[env]' in text:
        # Replace existing key if present
        pattern = _re.compile(r'^' + _re.escape(name) + r'\s*=.*$', _re.M)
        if pattern.search(text):
            text = pattern.sub(f'{name} = "{esc_val}"', text)
        else:
            # Insert after [env] line
            text = text.replace('[env]\n', f'[env]\n{name} = "{esc_val}"\n', 1)
    else:
        text = text.rstrip() + f'\n\n[env]\n{name} = "{esc_val}"\n'
    _LLM_CONFIG_PATH.write_text(text, encoding="utf-8")
    os.environ[name] = value
    return JSONResponse({"status": "saved"})


@app.get("/api/adapters/env-vars")
async def adapter_env_vars():
    """Return adapter families with their credential env vars and auth types."""
    import re as _re
    from collections import defaultdict as _dd
    adapters_dir = Path(__file__).parent / "adapters"
    families: dict = _dd(lambda: {"count": 0, "token_env": "", "auth_type": "none", "docs_url": "", "adapters": []})

    for fname in sorted(adapters_dir.iterdir()):
        if not fname.name.endswith(".py") or fname.name.startswith("__") or fname.name == "base.py":
            continue
        src = fname.read_text(encoding="utf-8", errors="ignore")
        family = fname.stem.split("_")[0]
        adapter_name = fname.stem.replace("_adapter", "").replace("_note", "")

        token_m = _re.search(r'_TOKEN_ENV\s*=\s*"([^"]*)"', src)
        auth_m = _re.search(r'_AUTH_TYPE\s*=\s*"([^"]*)"', src)
        docs_m = _re.search(r'_API_DOCS_URL\s*=\s*"([^"]*)"', src)

        token_env = token_m.group(1) if token_m else ""
        auth_type = auth_m.group(1) if auth_m else "none"
        docs_url = docs_m.group(1) if docs_m else ""

        entry = families[family]
        entry["count"] += 1
        if token_env and not entry["token_env"]:
            entry["token_env"] = token_env
        if auth_type and auth_type != "none" and entry["auth_type"] == "none":
            entry["auth_type"] = auth_type
        if docs_url and not entry["docs_url"]:
            entry["docs_url"] = docs_url
        if len(entry["adapters"]) < 5:
            entry["adapters"].append(adapter_name)

    result = []
    for family, data in sorted(families.items()):
        result.append({
            "family": family,
            "count": data["count"],
            "token_env": data["token_env"],
            "auth_type": data["auth_type"],
            "docs_url": data["docs_url"],
            "adapters": data["adapters"],
        })

    # Sort: families with credentials first, then alphabetical
    result.sort(key=lambda x: (x["token_env"] == "", x["family"]))
    return JSONResponse({"families": result})


# ── Tor lifecycle ─────────────────────────────────────────────────────────

_tor_manager = None


@app.get("/api/browse-file")
async def browse_file(title: str = "Select file", filter: str = "exe", initialdir: str = ""):
    try:
        import tkinter as tk
        from tkinter import filedialog
        filetypes = [("Executables", "*.exe *.bat *.cmd"), ("All files", "*.*")] if filter == "exe" else [("All files", "*.*")]
        loop = asyncio.get_event_loop()
        def _pick():
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            path = filedialog.askopenfilename(title=title, filetypes=filetypes, initialdir=initialdir or os.path.expanduser("~"))
            root.destroy()
            return path or ""
        path = await loop.run_in_executor(None, _pick)
        return JSONResponse({"path": path})
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=500)


@app.get("/api/tor/config")
async def tor_config_get():
    import shutil, tomllib
    cfg_path = Path.home() / ".picard" / "picard.toml"
    saved: dict = {}
    if cfg_path.exists():
        try:
            with open(cfg_path, "rb") as fh:
                saved = tomllib.load(fh).get("tor", {})
        except Exception:
            pass
    binary = saved.get("binary", "tor")
    socks_port = int(saved.get("socks_port", 9050))
    socks_host = saved.get("socks_host", "127.0.0.1")
    found = shutil.which(binary)
    return JSONResponse({
        "binary": binary,
        "socks_port": socks_port,
        "socks_host": socks_host,
        "binary_found": found is not None,
        "binary_resolved": found or "",
    })


@app.post("/api/tor/config")
async def tor_config_save(request: Request):
    import re, tomllib
    data = await request.json()
    binary = str(data.get("binary", "tor")).strip().strip('"').strip("'") or "tor"
    try:
        socks_port = int(data.get("socks_port", 9050))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="socks_port must be an integer")
    if not 1 <= socks_port <= 65535:
        raise HTTPException(status_code=400, detail="socks_port out of range")
    socks_host = str(data.get("socks_host", "127.0.0.1")).strip() or "127.0.0.1"
    if not re.fullmatch(r"[A-Za-z0-9.\-:\[\]]{1,253}", socks_host):
        raise HTTPException(status_code=400, detail="invalid socks_host")
    # This path is later executed by /api/tor/start, so it must be Tor itself.
    if any(c in binary for c in '"\r\n\x00'):
        raise HTTPException(status_code=400, detail="invalid binary path")
    if Path(binary).name.lower() not in ("tor", "tor.exe"):
        raise HTTPException(status_code=400, detail="binary must be the tor executable")
    if (os.sep in binary or "/" in binary) and not Path(binary).is_file():
        raise HTTPException(status_code=400, detail="tor binary not found at that path")
    binary_toml = json.dumps(binary)[1:-1]  # JSON escaping is valid TOML
    socks_host_toml = json.dumps(socks_host)[1:-1]
    cfg_path = Path.home() / ".picard" / "picard.toml"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    text = cfg_path.read_text(encoding="utf-8") if cfg_path.exists() else ""
    text = re.sub(r'\[tor\][^\[]*', '', text, flags=re.S).strip()
    text += f'\n\n[tor]\nbinary = "{binary_toml}"\nsocks_port = {socks_port}\nsocks_host = "{socks_host_toml}"\n'
    cfg_path.write_text(text, encoding="utf-8")
    return JSONResponse({"status": "saved"})


@app.get("/api/tor/status")
async def tor_status():
    import shutil, tomllib
    global _tor_manager
    running = _tor_manager is not None and _tor_manager._process is not None
    cfg_path = Path.home() / ".picard" / "picard.toml"
    tor_cfg: dict = {}
    if cfg_path.exists():
        try:
            with open(cfg_path, "rb") as fh:
                tor_cfg = tomllib.load(fh).get("tor", {})
        except Exception:
            pass
    binary = tor_cfg.get("binary", "tor")
    socks_port = int(tor_cfg.get("socks_port", 9050))
    found = shutil.which(binary)
    result: dict = {
        "running": running,
        "socks_proxy": f"socks5://127.0.0.1:{socks_port}",
        "binary": binary,
        "binary_found": found is not None,
        "binary_resolved": found or "",
    }
    if running:
        try:
            from picard.tor_proxy import check_tor
            check = await check_tor()
            result.update(check)
        except Exception as exc:
            result["check_error"] = str(exc)
    return JSONResponse(result)


@app.post("/api/tor/start")
async def tor_start():
    global _tor_manager
    if _tor_manager is not None:
        return JSONResponse({"status": "already_running", "socks_proxy": _tor_manager.socks_proxy})
    try:
        import tomllib
        from picard.tor import TorConfig, TorManager
        cfg_path = Path.home() / ".picard" / "picard.toml"
        tor_cfg: dict = {}
        if cfg_path.exists():
            try:
                with open(cfg_path, "rb") as fh:
                    tor_cfg = tomllib.load(fh).get("tor", {})
            except Exception:
                pass
        tc = TorConfig(
            tor_binary=tor_cfg.get("binary", "tor"),
            socks_port=int(tor_cfg.get("socks_port", 9050)),
        )
        mgr = TorManager(tc)
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, mgr.start)
        _tor_manager = mgr
        return JSONResponse({"status": "started", "socks_proxy": mgr.socks_proxy})
    except Exception as exc:
        return JSONResponse({"status": "error", "error": str(exc)}, status_code=500)


@app.post("/api/tor/stop")
async def tor_stop():
    global _tor_manager
    if _tor_manager is None:
        return JSONResponse({"status": "not_running"})
    try:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _tor_manager.stop)
    except Exception as exc:
        _tor_manager = None
        return JSONResponse({"status": "error", "error": str(exc)}, status_code=500)
    _tor_manager = None
    return JSONResponse({"status": "stopped"})


# ── helpers ───────────────────────────────────────────────────────────────

def _is_credential_param(name: str) -> bool:
    cred_words = {"key", "token", "secret", "password", "credential", "api_key",
                  "app_password", "auth", "access_key", "secret_key", "private_key"}
    lower = name.lower()
    return any(w in lower for w in cred_words)


_CATEGORY_MAP = {
    "network": {"dns", "doh", "dot", "doq", "mqtt", "icmp", "ntp", "ntp-ext", "snmp",
                "kafka-consumer-record",
                "snmp-trap", "sip", "coap", "amqp", "tftp", "ftp", "websocket",
                "grpc-metadata", "mdns", "ssdp", "udp", "tcp-options", "arp", "llmnr",
                "quic", "stun", "rtp", "bgp", "ospf", "vxlan", "gre", "netflow",
                "multicast", "proxy-protocol", "pop3", "smtp-imap", "irc", "finger",
                "gopher", "gemini", "ipv6-flowlabel", "lldp", "nfs", "rsync", "smb",
                "ssh", "stomp", "nats", "kafka", "zeromq", "syslog", "ipp",
                "dhcp", "radius", "http-headers", "wpad", "plan9",
                "coap-option", "dhcp-lease", "dns-question", "dns-txid", "dns-txt-record",
                "mdns-zeroconf", "mqtt-retain", "mqtt-will", "ntp-inflight", "ntp-ts",
                "sip-header", "smtp-header", "sms", "tcp-isn", "websocket-ext"},
    "social": {"bluesky", "reddit", "mastodon", "discord", "telegram", "matrix",
               "telegram-bot", "bittorrent",
               "slack", "nostr", "xmpp", "youtube-comments", "hackernews", "twitter",
               "stackoverflow", "spotify", "twitch", "tiktok", "linkedin", "tumblr",
               "wordpress", "medium", "flickr", "pinterest", "soundcloud", "imgur",
               "steam", "signal", "whatsapp",
               "discord-thread", "irc-channel", "mastodon-status", "matrix-room",
               "spotify-playlist", "wordpress-post", "xmpp-message"},
    "storage": {"s3", "redis", "memcached", "etcd", "consul", "couchdb", "sqlite-local",
                "ipfs-pin", "webdav-property",
                "sqlite-remote", "postgresql", "dynamodb", "mongodb", "cassandra",
                "neo4j", "clickhouse", "elasticsearch", "meilisearch", "gcs",
                "backblaze-b2", "wasabi", "minio", "do-spaces", "google-drive",
                "dropbox", "azure-blob", "cloudflare-kv", "cloudflare-r2", "vercel-kv",
                "firebase", "influxdb", "filesystem", "memory", "webdav",
                "caldav", "carddav", "ipfs",
                "aws-dynamodb", "aws-secretsmanager", "azure-keyvault", "azure-table",
                "box-note", "cassandra-row", "clickhouse-row", "cockroachdb-row",
                "consul-kv", "couchdb-doc", "dropbox-file", "elasticsearch-doc",
                "etcd-key", "firebase-rtdb", "firestore-doc", "gcs-object",
                "hazelcast-map", "influxdb-field",
                "mongodb-index-key", "mongodb-metadata",
                "mysql", "mysql-coldef", "mysql-coldefault", "mysql-column",
                "mysql-comment", "mysql-event", "mysql-index", "mysql-partition",
                "mysql-routine", "mysql-trigger", "mysql-user-attr", "mysql-user-comment",
                "mysql-view", "nats-kv", "nats-kv-ttl", "nats-object-store", "nats-jetstream",
                "onedrive-file", "opensearch-doc", "planetscale-row",
                "postgres-aggregate", "postgres-colcomment", "postgres-collation",
                "postgres-comment", "postgres-domain", "postgres-enum", "postgres-fdw",
                "postgres-function", "postgres-index", "postgres-matview",
                "postgres-ns-comment", "postgres-opfamily", "postgres-publication",
                "postgres-role", "postgres-rule", "postgres-schema", "postgres-sequence",
                "postgres-server", "postgres-tablespace", "postgres-trigger",
                "postgres-type", "postgres-view",
                "qdrant", "qdrant-collection", "qdrant-payload-extra",
                "rabbitmq-exchange", "rabbitmq-queue",
                "redis-acl", "redis-bitmap", "redis-geo", "redis-hash",
                "redis-hyperloglog", "redis-json", "redis-keyspace", "redis-list",
                "redis-lua", "redis-module", "redis-pubsub", "redis-script",
                "redis-set", "redis-sorted-set", "redis-stream", "redis-string-ttl",
                "redis-timeseries", "rethinkdb-doc", "s3-object-tag", "scylladb-row",
                "sqlite-schema", "storj-object", "supabase-row", "valkey",
                "victoria-metrics", "victoria-metrics-metric", "victoria-metrics-series",
                "victoria-metrics-tag",
                "zookeeper-acl", "zookeeper-config", "zookeeper-sequential", "zookeeper-znode"},
    "cloud": {"aws-sns", "aws-sqs", "google-pubsub", "discord-webhook",
              "slack-webhook", "teams-webhook", "pushover", "ntfy", "lambda",
              "gcp-functions", "webex",
              "amplitude-event", "datadog-event", "gcp-pubsub",
              "jaeger-log", "jaeger-trace", "mailchimp-campaign", "mailgun-message",
              "mixpanel-event", "opentelemetry-log", "pushover-notification",
              "segment-event", "sendgrid-template", "stripe-payment", "twilio-message",
              "zipkin-annotation", "zipkin-span"},
    "cicd": {"github", "github-actions", "github-gist", "gitlab", "gitlab-ci",
             "git-protocol",
             "gitlab-snippet", "k8s-configmap", "k8s-secret", "docker-labels",
             "docker-registry", "nomad", "vault", "google-sheets",
             "confluence", "notion", "airtable", "trello",
             "git-notes", "vault-secret"},
    "industrial": {"modbus", "opcua", "bacnet", "zigbee", "lorawan", "canbus",
                   "i2c", "spi", "uart", "modbus-register"},
    "radio": {"aprs", "packet-radio", "iridium", "lora-direct", "wifi-beacon",
              "bluetooth-le", "nfc-ndef"},
    "blockchain": {"ethereum", "bitcoin", "arweave", "solana", "polygon", "tezos",
                   "cardano", "stellar", "near",
                   "bitcoin-opreturn", "lightning"},
    "steganography": {"audio-stego", "exif", "steganography", "qr-code",
                      "unicode-stego", "html-comments", "css-stego", "zip-comment",
                      "pdf-metadata", "docx-metadata", "xlsx-hidden",
                      "elf-section", "pe-resource", "macho-segment", "barcode",
                      "bmp-reserved", "csv-header", "epub-metadata", "flac-metadata",
                      "geojson-property", "gif-comment", "id3-tags", "ini-comment",
                      "json-comment", "markdown-frontmatter", "mp4-atoms", "ndjson-record",
                      "odt-metadata", "ogg-comment", "plist-file", "rtf-metadata",
                      "svg-metadata", "toml-comment", "vtt-cue-note", "yaml-comment"},
    "identity": {"ldap", "kerberos", "saml", "jwt", "acme", "ct-log", "ocsp",
                 "openvpn", "wireguard", "tor",
                 "ldap-attribute"},
    "packages": {"npm-registry", "pypi", "crates", "rubygems", "maven", "homebrew",
                 "npm-config", "pip-conf"},
    "os-level": {"windows-registry", "unix-xattr", "named-pipe", "proc", "env-vars",
                 "authorized-keys", "crontab", "bashrc", "hosts-file", "sysctl",
                 "gitconfig", "known-hosts", "clipboard", "usb-hid",
                 "anon-pipe", "arp-table", "browser-cache", "browser-indexeddb",
                 "cpu-freq", "environ", "posix-sem", "proc-fd", "socket-rcvbuf"},
    "enterprise": {"jira", "servicenow", "zendesk", "freshdesk", "pagerduty",
                   "opsgenie", "datadog", "grafana", "sentry", "splunk",
                   "newrelic", "loki", "prometheus", "intercom", "mediawiki",
                   "fandom", "wandb", "huggingface",
                   "airtable-record", "algolia-record", "asana-task", "auth0-user",
                   "bitbucket-snippet", "clickup-task", "confluence-page",
                   "contentful-entry", "freshdesk-ticket", "ghost-post", "hackmd-note",
                   "hubspot-note", "intercom-note", "jira-issue", "linear-issue",
                   "notion-page", "okta-user", "pagerduty-incident", "shopify-metafield",
                   "trello-card", "zendesk-ticket"},
    "misc": {"osm", "google-maps-reviews", "ical", "vcard", "atom", "rss",
             "toml", "yaml", "browser-bookmark", "at-jobs", "minecraft",
             "calendar", "pastebin", "dpaste", "ix", "nullpointer",
             "usenet", "whois", "cloudflare-dns",
             "remote", "google-tasks", "http-etag", "ical-attendee"},
    "hardware-vulnerability": {"rowhammer", "halfdouble", "throwhammer", "cpu-cache"},
    "unconventional-substrate": {"mempool", "latency", "icmp-inflight",
                                  "proc-mem", "thermal", "hdd-smart",
                                  "sip-registrar", "sip-presence", "turn", "rtp-inflight",
                                  "gpu-vram", "hpack-table", "llm-context",
                                  "ollama-context", "ollama-tag"},
}

_TYPE_TO_CATEGORY: dict[str, str] = {}
for cat, types in _CATEGORY_MAP.items():
    for t in types:
        _TYPE_TO_CATEGORY[t] = cat


def _categorize_adapter(type_name: str) -> str:
    return _TYPE_TO_CATEGORY.get(type_name, "other")


def _escape_toml(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")


def _format_toml_key(k: str) -> str:
    if all(c.isalnum() or c in "-_" for c in k) and k:
        return k
    return '"' + _escape_toml(k) + '"'


def _toml_value(v: object) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        return f'"{_escape_toml(v)}"'
    if isinstance(v, list):
        items = ", ".join(_toml_value(x) for x in v)
        return f"[{items}]"
    if isinstance(v, dict):
        items = ", ".join(f"{_format_toml_key(k)} = {_toml_value(val)}" for k, val in v.items())
        return f"{{{items}}}"
    return f'"{_escape_toml(str(v))}"'


def _save_config(cfg: PicardConfig) -> None:
    """Write PicardConfig back to config.toml, preserving raid/scatter sections."""
    DEFAULT_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)

    preserved_sections: list[str] = []
    if DEFAULT_CONFIG_PATH.is_file():
        try:
            import tomllib
            existing = tomllib.loads(DEFAULT_CONFIG_PATH.read_text(encoding="utf-8"))
            if "raid" in existing:
                raw = existing["raid"]
                entries = raw if isinstance(raw, list) else [raw]
                for entry in entries:
                    section = ["[[raid]]\n"]
                    for rk, rv in entry.items():
                        section.append(f"{_format_toml_key(rk)} = {_toml_value(rv)}\n")
                    preserved_sections.append("".join(section))
            if "scatter" in existing:
                for name, profile in existing["scatter"].items():
                    section = [f"[scatter.{_format_toml_key(name)}]\n"]
                    for sk, sv in profile.items():
                        section.append(f"{_format_toml_key(sk)} = {_toml_value(sv)}\n")
                    preserved_sections.append("".join(section))
        except Exception as exc:
            logging.getLogger("picard.web").warning(
                "could not read existing config for section preservation: %s", exc
            )

    lines = ["[general]\n"]
    lines.append(f'index_db = "{_escape_toml(str(cfg.index_db))}"\n')
    lines.append(f"block_size = {cfg.block_size}\n")
    lines.append(f'block_kdf = "{cfg.block_kdf}"\n')
    lines.append(f'rm_mode = "{cfg.rm_mode}"\n')
    lines.append("\n")
    for entry in cfg.adapters:
        lines.append("[[adapters]]\n")
        lines.append(f'name = "{_escape_toml(entry.name)}"\n')
        lines.append(f'type = "{_escape_toml(entry.type)}"\n')
        lines.append(f"enabled = {'true' if entry.enabled else 'false'}\n")
        if getattr(entry, "tor_proxy", False):
            lines.append("tor_proxy = true\n")
        bm = getattr(entry, "browser_mode", "api")
        if bm != "api":
            lines.append(f'browser_mode = "{_escape_toml(bm)}"\n')
        for k, v in entry.params.items():
            lines.append(f"{_format_toml_key(k)} = {_toml_value(v)}\n")
        lines.append("\n")
    for section in preserved_sections:
        lines.append(section)
        lines.append("\n")
    import tempfile
    content = "".join(lines)
    fd, tmp = tempfile.mkstemp(
        dir=str(DEFAULT_CONFIG_PATH.parent), suffix=".tmp",
    )
    try:
        with open(fd, "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(tmp, str(DEFAULT_CONFIG_PATH))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def serve(host: str = "127.0.0.1", port: int = 8471) -> None:
    import uvicorn
    from picard.adapters.filesystem import FilesystemAdapter
    from picard.config import resolve_params
    from picard.journal import Journal
    from picard.raid import RaidLevel, RaidPool
    from picard.registry import instantiate

    cfg = load_config()
    db_path = cfg.index_db
    if db_path.startswith("~"):
        db_path = str(Path(db_path).expanduser())
    pp = os.environ.get("PICARD_INDEX_PASSPHRASE") or None
    index = Index(db_path, passphrase=pp)

    store_dir = Path("~/.picard/chunks").expanduser()
    by_name: dict[str, Adapter] = {}
    adapters: list[Adapter] = []
    for entry in cfg.adapters:
        if not entry.enabled:
            continue
        try:
            params = resolve_params(entry.params)
            adapter = instantiate(entry.type, **params)
            adapters.append(adapter)
            by_name[entry.name] = adapter
        except Exception:
            pass
    if cfg.raid:
        pooled_names: set[str] = set()
        pools: list[Adapter] = []
        for raid_entry in cfg.raid:
            pool_adapters = [by_name[n] for n in raid_entry.adapters if n in by_name]
            if len(pool_adapters) < 2:
                continue
            level = RaidLevel(raid_entry.level)
            pool = RaidPool(pool_adapters, level, mirror_count=raid_entry.mirror_count)
            pools.append(pool)
            pooled_names.update(raid_entry.adapters)
        remaining = [a for a in adapters if not any(
            name in pooled_names for name, obj in by_name.items() if obj is a
        )]
        adapters = pools + remaining
    if not adapters:
        store_dir.mkdir(parents=True, exist_ok=True)
        adapters = [FilesystemAdapter(store_dir)]

    journal = Journal(index.connection, write_lock=index.write_lock)
    orch = Orchestrator(adapters, index, journal=journal, **orchestrator_options(cfg))
    _set_state(orch, index)

    print(f"PICARD dashboard: {login_url(host, port)}", flush=True)
    uvicorn.run(app, host=host, port=port, log_level="info")
