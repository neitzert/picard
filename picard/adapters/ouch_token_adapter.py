"""OUCH TOKEN adapter.

Primary storage is in-process; protocol field serves as visible commitment.
"""

from __future__ import annotations
import json, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_NAME          = "ouch-token"
_API_DOCS_URL  = "https://www.nasdaqtrader.com/content/technicalsupport/specifications/TradingProducts/OUCH5.0.pdf"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:9789483df85c89ba"
_AUTH_TYPE     = "none"

class OuchTokenAdapter(Adapter):
    def __init__(self, *, max_chunk_bytes: int = 65536) -> None:
        self._max = max_chunk_bytes
        self._store: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=self._max, persistent=False,
            ordered=False, ttl_seconds=None, rate_limit_per_min=120,
            tags={"substrate": _NAME, "category": "finance"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        self._store[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        return self._store[json.loads(ref.location)["token"]]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return self._store.pop(json.loads(ref.location)["token"], None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        out = []
        for token, enc in list(self._store.items()):
            try:
                if Chunk.decode(enc).manifest_id == manifest_id:
                    out.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
            except Exception:
                pass
        return out

    async def health_check(self) -> bool:
        return True
