"""Compound governance proposal adapter -- in-process description encoding."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API_DOCS_URL  = "https://compound.finance/docs"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class CompoundProposalAdapter(Adapter):
    """In-process adapter: encodes chunks as Compound governance proposal description."""

    NAME = "compound-proposal"

    def __init__(self, eth_private_key: str = "", rpc_url: str = "https://cloudflare-eth.com") -> None:
        self._key = eth_private_key
        self._rpc_url = rpc_url

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=16_384,
            persistent=False,
            ordered=True,
            rate_limit_per_min=5,
            tags={"protocol": "compound", "field": "proposal.description"},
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
