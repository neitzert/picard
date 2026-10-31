"""Async.art layer description adapter -- stores chunks in layer description."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef


class AsyncArtNoteAdapter(Adapter):
    """In-process adapter: encodes chunks as Async.art layer description."""

    NAME = "async-art-note"

    def __init__(self, async_art_token: str = "") -> None:
        self._token = async_art_token

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=4096,
            persistent=False,
            ordered=True,
            rate_limit_per_min=100,
            tags={"protocol": "async-art", "field": "layer.description"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        loc = json.dumps({"description": encoded_chunk})
        return StoredChunkRef(adapter_name=self.NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        return json.loads(ref.location)["description"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        return True
