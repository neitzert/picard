"""Aave position note adapter -- stores chunks as Aave position notes (in-process)."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "aave-position-note"
_API_DOCS_URL  = "https://docs.aave.com/developers/"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:0ffcfaad49916a4b"
_AUTH_TYPE     = "none"


class AavePositionNoteAdapter(Adapter):
    """Scatter chunks via Aave position note encoding (in-process cache)."""

    def __init__(self, *, max_chunk_bytes: int = 2048) -> None:
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "finance", "platform": "aave"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        position_id = "0x" + uuid.uuid4().hex[:40]
        loc = json.dumps({"position_id": position_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"aave-position-note chunk not in cache: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return self._cache.pop(ref.location, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        return True
