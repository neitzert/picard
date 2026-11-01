"""Curve pool name adapter -- in-process encoding using pool name bytes."""

from __future__ import annotations

import base64
import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API_DOCS_URL  = "https://resources.curve.fi/base-features/understanding-curve"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class CurvePoolNameAdapter(Adapter):
    """In-process adapter: encodes chunks as Curve pool name hex bytes."""

    NAME = "curve-pool-name"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=31,
            persistent=False,
            ordered=True,
            rate_limit_per_min=10000,
            tags={"protocol": "curve", "field": "pool.name"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        raw = encoded_chunk.encode("utf-8")
        if len(raw) > 31:
            raise ValueError(f"Curve pool name limited to 31 bytes, got {len(raw)}")
        padded = raw.ljust(32, b"\x00")
        pool_name_hex = padded.hex()
        loc = json.dumps({"name_hex": pool_name_hex, "len": len(raw)})
        return StoredChunkRef(adapter_name=self.NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        data = json.loads(ref.location)
        raw = bytes.fromhex(data["name_hex"])[: data["len"]]
        return raw.decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        return True
