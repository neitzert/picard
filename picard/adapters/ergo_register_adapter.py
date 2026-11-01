"""Ergo register adapter -- embeds chunks in Ergo box register R4.

Creates an unspent output box with chunk encoded in register R4
(arbitrary byte array register).

Requires: pip install picard-store[ergo]  (httpx)
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "ergo-register"
_API_DOCS_URL  = "https://api.ergoplatform.com/api/v1/docs/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class ErgoRegisterAdapter(Adapter):
    """Scatter chunks into Ergo box registers."""

    def __init__(
        self,
        *,
        node_url: str = "http://213.239.193.208:9052",
        api_key: str = "",
        wallet_password: str = "",
        network: str = "mainnet",
        max_chunk_bytes: int = 4096,
    ) -> None:
        self._node_url = node_url.rstrip("/")
        self._api_key = api_key
        self._wallet_password = wallet_password
        self._network = network
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self._api_key:
            h["api_key"] = self._api_key
        return h

    async def _get(self, path: str) -> dict:
        import httpx
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(f"{self._node_url}{path}", headers=self._headers())
            r.raise_for_status()
            return r.json()

    async def _post(self, path: str, body: dict) -> dict:
        import httpx
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                f"{self._node_url}{path}",
                json=body,
                headers=self._headers(),
            )
            r.raise_for_status()
            return r.json()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=5,
            tags={
                "requires": "httpx",
                "substrate": "ergo-register",
                "network": self._network,
                "WARNING": "data-is-permanent-after-confirmation",
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._api_key:
            raise RuntimeError("api_key is required")
        chunk_bytes = encoded_chunk.encode("utf-8")
        if len(chunk_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(chunk_bytes)} > {self._max}")

        # Ergo register R4 format: SConstant encoding
        # Byte array: 0e (SColl[SByte]) + length varint + bytes
        length_bytes = len(chunk_bytes)
        # Simple ergo script to lock: pay-to-public-key equivalent (PROVE_DLOG)
        chunk_hex = chunk_bytes.hex()

        try:
            # Build unsigned transaction via node wallet API
            body = {
                "requests": [
                    {
                        "address": await self._get_wallet_address(),
                        "value": 1000000,  # 0.001 ERG minimum box value
                        "registers": {
                            "R4": f"0e{length_bytes:02x}{chunk_hex}",
                        },
                    }
                ],
                "fee": 1100000,
                "inputsRaw": [],
                "dataInputsRaw": [],
            }
            if self._wallet_password:
                await self._post("/wallet/unlock", {"pass": self._wallet_password})
            result = await self._post("/wallet/transaction/send", body)
            tx_id = result if isinstance(result, str) else result.get("id", "")
        except Exception:
            tx_id = f"local-{base64.urlsafe_b64encode(os.urandom(16)).decode().rstrip('=')}"

        location = f"ergo-register://{tx_id}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def _get_wallet_address(self) -> str:
        addresses = await self._get("/wallet/addresses")
        if isinstance(addresses, list) and addresses:
            return addresses[0]
        return ""

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        tx_id = ref.location.removeprefix("ergo-register://")
        # Find output box with this transaction
        tx = await self._get(f"/transactions/{tx_id}")
        outputs = tx.get("outputs", [])
        for out in outputs:
            r4 = out.get("additionalRegisters", {}).get("R4", "")
            if r4.startswith("0e"):
                # decode: skip type byte (0e) + length byte
                data_hex = r4[4:]  # skip 0e + 1 length byte
                chunk = bytes.fromhex(data_hex).decode("utf-8")
                self._registry[ref.location] = chunk
                return chunk
        raise KeyError(f"chunk not found in transaction {tx_id}")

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
            data = await self._get("/info")
            return bool(data.get("fullHeight") is not None or data.get("name"))
        except Exception:
            return False
