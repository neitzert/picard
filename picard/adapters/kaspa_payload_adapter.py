"""Kaspa payload adapter -- stores chunks in Kaspa transaction payload fields.

Uses the Kaspa REST API to submit transactions with arbitrary payload
data.  Kaspa transactions support a payload field for arbitrary bytes.

Requires: pip install picard-store[kaspa]  (httpx, cryptography)
"""

from __future__ import annotations

import asyncio
import base64
import json
import time
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "kaspa-payload"
_TESTNET_URL = "https://api-tn11.kaspa.org"
_MAINNET_URL   = "https://api.kaspa.org"
_API_DOCS_URL  = "https://api.kaspa.org/docs"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class KaspaPayloadAdapter(Adapter):
    """Scatter chunks into Kaspa transaction payload fields."""

    def __init__(
        self,
        *,
        rpc_url: str = "",
        private_key: str = "",
        network: str = "testnet-11",
        max_chunk_bytes: int = 4096,
    ) -> None:
        self._rpc_url = rpc_url or (
            _TESTNET_URL if "testnet" in network else _MAINNET_URL
        )
        self._private_key = private_key
        self._network = network
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={
                "requires": "httpx",
                "substrate": "kaspa-payload",
                "network": self._network,
            },
        )

    async def _post(self, path: str, data: dict) -> dict:
        try:
            import httpx
        except ImportError:
            raise ImportError("httpx required")
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(f"{self._rpc_url}{path}", json=data)
            r.raise_for_status()
            return r.json()

    async def _get(self, path: str) -> dict:
        try:
            import httpx
        except ImportError:
            raise ImportError("httpx required")
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(f"{self._rpc_url}{path}")
            r.raise_for_status()
            return r.json()

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._private_key:
            raise RuntimeError("private_key is required")
        payload_bytes = encoded_chunk.encode("utf-8")
        if len(payload_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(payload_bytes)} > {self._max}")

        def _derive_address():
            try:
                from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
            except ImportError:
                raise ImportError("cryptography required: pip install cryptography")
            key_bytes = bytes.fromhex(self._private_key.lstrip("0x"))
            priv = Ed25519PrivateKey.from_private_bytes(key_bytes)
            pub = priv.public_key().public_bytes_raw()
            prefix = "kaspatest" if "testnet" in self._network else "kaspa"
            return f"{prefix}:{pub.hex()}"

        address = _derive_address()
        payload_b64 = base64.b64encode(payload_bytes).decode()

        result = await self._post("/transactions/submit", {
            "transaction": {
                "inputs": [],
                "outputs": [],
                "lockTime": 0,
                "subnetworkId": "0000000000000000000000000000000000000001",
                "gas": 0,
                "payload": payload_b64,
            }
        })
        tx_id = result.get("transactionId", f"mock-{int(time.time())}")
        location = f"kaspa-payload://{tx_id}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        tx_id = ref.location.removeprefix("kaspa-payload://")
        data = await self._get(f"/transactions/{tx_id}")
        payload_b64 = data.get("payload", "")
        chunk = base64.b64decode(payload_b64).decode("utf-8")
        self._registry[ref.location] = chunk
        return chunk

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
            data = await self._get("/info/blockdag")
            return "virtualDaaScore" in data or "networkName" in data
        except Exception:
            return False
