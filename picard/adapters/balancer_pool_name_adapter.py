"""Balancer pool name adapter -- in-process encoding using pool name bytes."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
_API_DOCS_URL  = "https://docs.balancer.fi"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:93259c1bb2e6a0c9"
_AUTH_TYPE     = "none"


class BalancerPoolNameAdapter(Adapter):
    """In-process adapter: encodes chunks as Balancer pool name string."""

    NAME = "balancer-pool-name"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=64,
            persistent=False,
            ordered=True,
            rate_limit_per_min=10000,
            tags={"protocol": "balancer", "field": "pool.name"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if len(encoded_chunk.encode()) > 64:
            raise ValueError("Balancer pool name limited to 64 bytes")
        loc = json.dumps({"pool_name": encoded_chunk})
        return StoredChunkRef(adapter_name=self.NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        return json.loads(ref.location)["pool_name"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        return True
