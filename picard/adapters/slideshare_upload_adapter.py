"""SlideShare presentation upload adapter (in-process cache) -- in-process cache adapter."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "slideshare-upload"
_API_DOCS_URL  = "https://www.slideshare.net/developers"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:1734eb0b4aa01ff3"
_AUTH_TYPE     = "none"


class SlideShareUploadAdapter(Adapter):
    """SlideShare presentation upload adapter (in-process cache)."""

    def __init__(
        self, *, max_chunk_bytes: int = 5242880,
    ) -> None:
        pass
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=False,
            tags={"substrate": "document-hosting"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        key = uuid.uuid4().hex
        loc = json.dumps({"id": key})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is None:
            raise KeyError(f"chunk not in cache: {ref.location}")
        return cached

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

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {
            "used_bytes": used,
            "free_bytes": None,
            "total_bytes": None,
            "chunk_count": len(self._cache),
        }
