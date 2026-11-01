"""Epic Games catalog item adapter -- stores chunks in catalog item descriptions (in-process)."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "epicgames-item"
_API_DOCS_URL  = "https://dev.epicgames.com/docs/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class EpicGamesItemAdapter(Adapter):
    """Scatter chunks via Epic Games catalog item descriptions (in-process cache)."""

    def __init__(self, *, max_chunk_bytes: int = 32768) -> None:
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "gaming", "platform": "epicgames"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        item_id = uuid.uuid4().hex[:16]
        loc = json.dumps({"item_id": item_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"epicgames-item chunk not in cache: {ref.location}")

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
