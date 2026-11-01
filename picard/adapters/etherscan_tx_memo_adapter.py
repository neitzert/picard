"""Etherscan transaction memo adapter -- stores chunks in-process (Etherscan is read-only)."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "etherscan-tx-memo"
_API_DOCS_URL  = "https://docs.etherscan.io/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class EtherscanTxMemoAdapter(Adapter):
    """Scatter chunks via Etherscan transaction input data field (in-process only).

    Etherscan itself is a block explorer without write access.  This adapter
    encodes chunks in-process, mirroring the pattern of attaching data to
    Ethereum transaction input fields for later retrieval from the chain.
    """

    def __init__(self, *, max_chunk_bytes: int = 2048) -> None:
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "finance", "platform": "etherscan"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        tx_hash = "0x" + uuid.uuid4().hex + uuid.uuid4().hex[:32]
        loc = json.dumps({"tx_hash": tx_hash})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"etherscan-tx-memo chunk not in cache: {ref.location}")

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
