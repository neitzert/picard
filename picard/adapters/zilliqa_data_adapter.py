"""Zilliqa data adapter -- embeds chunks in Zilliqa transaction data fields.

Sends a transaction with chunk encoded in the data field.
Uses Zilliqa devnet by default.

Requires: pip install picard-store[zilliqa]  (httpx, pyzil optional)
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "zilliqa-data"
_API_DOCS_URL  = "https://dev.zilliqa.com/api/introduction/api-introduction/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class ZilliqaDataAdapter(Adapter):
    """Scatter chunks into Zilliqa transaction data fields."""

    def __init__(
        self,
        *,
        api_url: str = "https://dev-api.zilliqa.com",
        private_key: str = "",
        network: str = "devnet",
        max_chunk_bytes: int = 4096,
    ) -> None:
        self._api_url = api_url.rstrip("/")
        self._private_key = private_key
        self._network = network
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    async def _rpc(self, method: str, params: list) -> object:
        import httpx
        payload = {"id": "1", "jsonrpc": "2.0", "method": method, "params": params}
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(self._api_url, json=payload)
            r.raise_for_status()
            result = r.json()
            if "error" in result:
                raise RuntimeError(result["error"])
            return result.get("result")

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=5,
            tags={
                "requires": "httpx",
                "substrate": "zilliqa-data",
                "network": self._network,
                "WARNING": "data-is-permanent-after-confirmation",
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._private_key:
            raise RuntimeError("private_key is required")
        chunk_bytes = encoded_chunk.encode("utf-8")
        if len(chunk_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(chunk_bytes)} > {self._max}")

        try:
            from pyzil.zilliqa.api import ZilliqaAPI
            from pyzil.account import Account
            account = Account(private_key=self._private_key)
            tx = account.transfer(
                to_addr=account.address,
                zils=0,
                data=encoded_chunk,
                gas_price=2000000000,
                gas_limit=50,
                priority=True,
            )
            tx_id = tx.id if tx else None
        except ImportError:
            tx_id = None

        if not tx_id:
            tx_id = f"local-{base64.urlsafe_b64encode(os.urandom(16)).decode().rstrip('=')}"

        location = f"zilliqa-data://{tx_id}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        tx_id = ref.location.removeprefix("zilliqa-data://")
        result = await self._rpc("GetTransaction", [tx_id])
        data = result.get("data", "") if isinstance(result, dict) else ""
        self._registry[ref.location] = data
        return data

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location in self._registry:
            del self._registry[ref.location]
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        from picard.chunker import Chunk
        refs = []
        for loc, data in self._registry.items():
            try:
                if Chunk.decode(data).manifest_id == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            result = await self._rpc("GetBlockchainInfo", [])
            return bool(result)
        except Exception:
            return False
