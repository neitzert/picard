"""Loopring L2 transfer memo adapter -- stores chunks in transfer memo field."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_LOOPRING_API  = "https://api3.loopring.io/api/v3"
_API_DOCS_URL  = "https://docs3.loopring.io/en/"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class LoopringCalldataAdapter(Adapter):
    """Store chunks in Loopring L2 transfer memo field."""

    NAME = "loopring-storage"

    def __init__(self, loopring_api_key: str = "", account_id: int = 0) -> None:
        self._api_key = loopring_api_key
        self._account_id = account_id
        self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=128,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"protocol": "loopring", "field": "transfer.memo"},
        )

    async def _ensure_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if len(encoded_chunk.encode()) > 128:
            raise ValueError("Loopring memo limited to 128 bytes")
        session = await self._ensure_session()
        headers = {"X-API-KEY": self._api_key}
        payload = {
            "exchange": "0x0BABA1Ad5bE3a5C0a66E7ac838a129Bf948f1eA4",
            "payerId": self._account_id,
            "payeeId": self._account_id,
            "token": {"tokenId": 0, "volume": "0"},
            "storageId": 1,
            "validUntil": 9999999999,
            "memo": encoded_chunk,
        }
        async with session.post(f"{_LOOPRING_API}/user/transfer", json=payload, headers=headers) as resp:
            data = await resp.json()
        tx_hash = data.get("hash", "")
        if not tx_hash:
            raise RuntimeError(f"Loopring transfer failed: {data}")
        return StoredChunkRef(adapter_name=self.NAME, location=json.dumps({"hash": tx_hash, "memo": encoded_chunk}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        data = json.loads(ref.location)
        return data.get("memo", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            session = await self._ensure_session()
            async with session.get(f"{_LOOPRING_API}/timestamp") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
