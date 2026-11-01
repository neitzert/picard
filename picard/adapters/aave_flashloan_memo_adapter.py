"""Aave flashloan params adapter -- in-process encoding in params bytes."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef


_API_DOCS_URL  = "https://docs.aave.com/developers/guides/flash-loans"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"

class AaveFlashloanMemoAdapter(Adapter):
    """In-process adapter: encodes chunks as Aave flashloan params bytes."""

    NAME = "aave-flashloan-memo"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=8192,
            persistent=False,
            ordered=True,
            rate_limit_per_min=10000,
            tags={"protocol": "aave", "field": "flashloan.params"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        raw = encoded_chunk.encode("utf-8")
        params_hex = "0x" + raw.hex()
        loc = json.dumps({"params_hex": params_hex, "len": len(raw)})
        return StoredChunkRef(adapter_name=self.NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        data = json.loads(ref.location)
        raw = bytes.fromhex(data["params_hex"][2:])
        return raw.decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        return True
