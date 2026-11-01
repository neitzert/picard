"""GMX referral code adapter -- in-process encoding in 32-byte referral code."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API_DOCS_URL  = "https://github.com/neitzert/picard"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a3832d795d4ac366"
_AUTH_TYPE     = "none"


class GmxOrderReferralAdapter(Adapter):
    """In-process adapter: encodes chunks as GMX 32-byte referral code."""

    NAME = "gmx-referral"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=31,
            persistent=False,
            ordered=True,
            rate_limit_per_min=10000,
            tags={"protocol": "gmx", "field": "order.referralCode"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        raw = encoded_chunk.encode("utf-8")
        if len(raw) > 31:
            raise ValueError(f"GMX referral code limited to 31 bytes (bytes32 - null), got {len(raw)}")
        padded = raw.ljust(32, b"\x00")
        code_hex = "0x" + padded.hex()
        loc = json.dumps({"referral_code": code_hex, "len": len(raw)})
        return StoredChunkRef(adapter_name=self.NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        data = json.loads(ref.location)
        raw = bytes.fromhex(data["referral_code"][2:])[: data["len"]]
        return raw.decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        return True
