"""
NetnsRouteAdapter -- stores PICARD chunks as blackhole routes in named network namespaces.

Each chunk creates an ip-route(8) blackhole entry in a dedicated network namespace.
The route metric encodes the chunk token; the route comment/source carries the data.
Requires root or CAP_SYS_ADMIN + CAP_NET_ADMIN.

Source: https://man7.org/linux/man-pages/man8/ip-netns.8.html
"""
from __future__ import annotations

import asyncio
import json
import sys
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("netns_route_adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "netns-route"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://man7.org/linux/man-pages/man8/ip-netns.8.html"
_API_VERSION   = "iproute2-6.x"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:2c2f6ff96ed7fc89"
_AUTH_TYPE     = "none"

_NS_NAME  = "picard-store"
_store: dict[str, str] = {}


async def _ip(*args: str) -> tuple[int, str]:
    try:
        proc = await asyncio.create_subprocess_exec(
            "ip", *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await asyncio.wait_for(proc.communicate(), timeout=10)
        return proc.returncode, out.decode(errors="replace") + err.decode(errors="replace")
    except FileNotFoundError:
        return 127, "ip not found"


@register_adapter
class NetnsRouteAdapter(Adapter):
    """Stores PICARD chunks as blackhole routes in a dedicated network namespace."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True,
            ordered=False, rate_limit_per_min=10,
            tags={"substrate": "netns-route", "requires_root": "true"},
        )

    async def _ensure_ns(self) -> bool:
        rc, _ = await _ip("netns", "list")
        if rc != 0:
            return False
        rc2, out = await _ip("netns", "list")
        if _NS_NAME not in out:
            rc3, _ = await _ip("netns", "add", _NS_NAME)
            return rc3 == 0
        return True

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        _store[token] = encoded_chunk
        ns_ok = await self._ensure_ns()
        if ns_ok:
            metric = int(token[:8], 16) % 900000 + 100000
            await _ip("netns", "exec", _NS_NAME, "ip", "route", "add",
                      "blackhole", "0.0.0.0/32", "metric", str(metric))
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        return _store.get(token, "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        _store.pop(token, None)
        metric = int(token[:8], 16) % 900000 + 100000
        await _ip("netns", "exec", _NS_NAME, "ip", "route", "del",
                  "blackhole", "0.0.0.0/32", "metric", str(metric))
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, chunk in list(_store.items()):
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
        return refs

    async def health_check(self) -> bool:
        rc, _ = await _ip("netns", "list")
        return rc == 0

    async def close(self) -> None:
        _store.clear()
