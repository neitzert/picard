"""
HpackTableAdapter -- stores PICARD chunks in an in-process HPACK dynamic table.

HPACK (RFC 7541) defines a header compression table used by HTTP/2. The dynamic
table is normally transient per-connection; here we hold a persistent table
as an in-process registry of (name, value) header pairs encoding chunked data.

Source: https://httpwg.org/specs/rfc7541.html
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "hpack-table"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://httpwg.org/specs/rfc7541.html"
_API_VERSION   = "RFC-7541"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:afb3ed5e491212a0"
_AUTH_TYPE     = "none"

_table: list[tuple[str, str]] = []  # (name, value) pairs -- the dynamic table
_index_map: dict[str, int] = {}     # token -> table position


@register_adapter
class HpackTableAdapter(Adapter):
    """Stores PICARD chunks as entries in an in-process HPACK dynamic table."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=False,
            ordered=True, rate_limit_per_min=1000,
            tags={"substrate": "hpack-table"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        name  = f"x-picard-{token[:16]}"
        _table.append((name, encoded_chunk))
        _index_map[token] = len(_table) - 1
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        idx = _index_map.get(token)
        if idx is None or idx >= len(_table):
            return ""
        return _table[idx][1]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        idx = _index_map.pop(token, None)
        if idx is None or idx >= len(_table):
            return False
        _table[idx] = ("x-picard-deleted", "")
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, idx in list(_index_map.items()):
            if idx < len(_table) and manifest_id in _table[idx][1]:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
        return refs

    async def health_check(self) -> bool:
        return True

    async def close(self) -> None:
        _table.clear()
        _index_map.clear()
