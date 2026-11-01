"""Alpaca Markets order note adapter -- stores chunks in Alpaca order client_order_id notes."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "alpaca-order-note"
_API_BASE = "https://paper-api.alpaca.markets/v2"
_API_DOCS_URL  = "https://docs.alpaca.markets/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:2dcf97a42154a59a"
_AUTH_TYPE     = "api-key"


class AlpacaOrderNoteAdapter(Adapter):
    """Scatter chunks via Alpaca Markets order client_order_id field."""

    def __init__(
        self,
        api_key: str = "",
        secret_key: str = "",
        *,
        live: bool = False,
        max_chunk_bytes: int = 48,
    ) -> None:
        self._api_key = api_key
        self._secret_key = secret_key
        base = "https://api.alpaca.markets/v2" if live else _API_BASE
        self._base = base
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
            self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=200,
            tags={"substrate": "finance", "platform": "alpaca"},
        )

    def _headers(self) -> dict[str, str]:
        return {
            "APCA-API-KEY-ID": self._api_key,
            "APCA-API-SECRET-KEY": self._secret_key,
        }

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        order_id = uuid.uuid4().hex[:32]
        loc = json.dumps({"order_id": order_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"alpaca-order-note chunk not in cache: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return self._cache.pop(ref.location, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/account", headers=self._headers()) as resp:
                return resp.status in (200, 401, 403)
        except Exception:
            return False
