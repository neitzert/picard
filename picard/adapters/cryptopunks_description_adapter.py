"""CryptoPunks attribute adapter -- in-process encoding via punk type/accessory bytes."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API_DOCS_URL  = "https://cryptopunks.app/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class CryptopunksDescriptionAdapter(Adapter):
    """In-process adapter: encodes chunks as CryptoPunks attribute encoding."""

    NAME = "cryptopunks-desc"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=256,
            persistent=False,
            ordered=True,
            rate_limit_per_min=10000,
            tags={"protocol": "cryptopunks", "field": "punk.attributes"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if len(encoded_chunk.encode()) > 256:
            raise ValueError("CryptoPunks attribute encoding limited to 256 bytes")
        raw = encoded_chunk.encode("utf-8")
        attrs_hex = raw.hex()
        loc = json.dumps({"attrs_hex": attrs_hex, "len": len(raw)})
        return StoredChunkRef(adapter_name=self.NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        data = json.loads(ref.location)
        raw = bytes.fromhex(data["attrs_hex"])[: data["len"]]
        return raw.decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        return True
