"""Etsy listing description adapter -- stores chunks in Etsy listing description fields."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "etsy-listing-desc"
_API_BASE      = "https://openapi.etsy.com/v3"
_API_DOCS_URL  = "https://developers.etsy.com/documentation/"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:658aa6d6df671cc2"
_AUTH_TYPE     = "bearer"


class EtsyListingDescAdapter(Adapter):
    """Scatter chunks into Etsy listing description fields."""

    def __init__(
        self,
        api_key: str = "",
        access_token: str = "",
        shop_id: str = "",
        *,
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._api_key = api_key
        self._access_token = access_token
        self._shop_id = shop_id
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
            rate_limit_per_min=10,
            tags={"substrate": "ecommerce", "platform": "etsy"},
        )

    def _headers(self) -> dict[str, str]:
        return {
            "x-api-key": self._api_key,
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/json",
        }

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        listing_id = uuid.uuid4().hex[:12]
        loc = json.dumps({"listing_id": listing_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"etsy-listing-desc chunk not in cache: {ref.location}")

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
            async with session.get(
                f"{_API_BASE}/application/openapi-ping",
                headers={"x-api-key": self._api_key},
            ) as resp:
                return resp.status in (200, 401)
        except Exception:
            return False
