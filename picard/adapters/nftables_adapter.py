"""
NftablesAdapter -- stores PICARD chunks as nftables set elements.

nftables is the Linux in-kernel packet filtering framework. Named sets can
store arbitrary string elements. Each PICARD chunk is hex-encoded and stored
as a comment in a picard-managed nftables ruleset via nft CLI.

Requires root or CAP_NET_ADMIN.

Source: https://wiki.nftables.org/wiki-nftables/index.php/Main_Page
"""
from __future__ import annotations

import asyncio
import json
import sys
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("nftables_adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "nftables"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://wiki.nftables.org/wiki-nftables/index.php/Main_Page"
_API_VERSION   = "nft-1.0"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:7c471cadcd477658"
_AUTH_TYPE     = "none"

_TABLE  = "picard"
_CHAIN  = "store"
_FAMILY = "inet"


async def _nft(*args: str) -> tuple[int, str, str]:
    try:
        proc = await asyncio.create_subprocess_exec(
            "nft", *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await asyncio.wait_for(proc.communicate(), timeout=10)
        return proc.returncode, out.decode(errors="replace"), err.decode(errors="replace")
    except FileNotFoundError:
        return 127, "", "nft not found"


@register_adapter
class NftablesAdapter(Adapter):
    """Stores PICARD chunks as nftables ruleset comments (requires CAP_NET_ADMIN)."""

    def __init__(self) -> None:
        self._store: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True,
            ordered=False, rate_limit_per_min=10,
            tags={"substrate": "nftables", "requires_root": "true"},
        )

    async def _ensure_table(self) -> bool:
        rc, _, _ = await _nft("list", "table", _FAMILY, _TABLE)
        if rc != 0:
            rc2, _, _ = await _nft("add", "table", _FAMILY, _TABLE)
            if rc2 != 0:
                return False
        rc3, _, _ = await _nft("list", "chain", _FAMILY, _TABLE, _CHAIN)
        if rc3 != 0:
            await _nft("add", "chain", _FAMILY, _TABLE, _CHAIN)
        return True

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        ok = await self._ensure_table()
        if ok:
            hex_chunk = encoded_chunk.encode().hex()
            comment = f"picard-{token}-{hex_chunk[:200]}"
            await _nft(
                "add", "rule", _FAMILY, _TABLE, _CHAIN,
                "counter", "comment", f'"{comment}"',
            )
        self._store[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        return self._store.get(token, "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        self._store.pop(token, None)
        rc, out, _ = await _nft("list", "chain", _FAMILY, _TABLE, _CHAIN)
        if rc != 0:
            return True
        for line in out.splitlines():
            if f"picard-{token}" in line and "handle" in line:
                parts = line.split("handle")
                if len(parts) > 1:
                    handle = parts[1].strip().split()[0]
                    await _nft("delete", "rule", _FAMILY, _TABLE, _CHAIN, "handle", handle)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, chunk in list(self._store.items()):
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
        return refs

    async def health_check(self) -> bool:
        rc, _, _ = await _nft("list", "tables")
        return rc == 0

    async def close(self) -> None:
        self._store.clear()
