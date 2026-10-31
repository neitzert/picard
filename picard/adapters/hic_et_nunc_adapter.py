"""Hic Et Nunc legacy Tezos NFT adapter -- in-process description encoding."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef


class HicEtNuncAdapter(Adapter):
    """In-process adapter: encodes chunks as Hic Et Nunc (HEN) token description."""

    NAME = "hicetnunc-desc"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=2048,
            persistent=False,
            ordered=True,
            rate_limit_per_min=10000,
            tags={"protocol": "hic-et-nunc", "chain": "tezos", "field": "token.description"},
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
