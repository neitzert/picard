"""Standard Notes adapter -- stores chunks as Standard Notes (in-process; PICARD handles encryption)."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "standard-notes"
_API_DOCS_URL  = "https://standardnotes.com/help/developers"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class StandardNotesAdapter(Adapter):
    """Scatter chunks as Standard Notes encrypted notes (in-process cache).

    Standard Notes encrypts everything client-side.  PICARD handles
    the content encryption; this adapter stores the already-encrypted
    chunk strings in-process (and optionally syncs via the SN API).
    """

    def __init__(self, *, max_chunk_bytes: int = 65536) -> None:
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "productivity", "platform": "standard-notes"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        note_id = str(uuid.uuid4())
        loc = json.dumps({"note_id": note_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"standard-notes chunk not in cache: {ref.location}")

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
