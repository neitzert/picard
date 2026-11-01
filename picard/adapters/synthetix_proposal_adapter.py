"""Synthetix SIP/SCCP proposal adapter -- in-process description encoding."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API_DOCS_URL  = "https://sips.synthetix.io"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:7c9d95482854bbfd"
_AUTH_TYPE     = "none"


class SynthetixProposalAdapter(Adapter):
    """In-process adapter: encodes chunks as Synthetix SIP/SCCP description."""

    NAME = "synthetix-proposal"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=16_384,
            persistent=False,
            ordered=True,
            rate_limit_per_min=100,
            tags={"protocol": "synthetix", "field": "sip.description"},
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
