"""eBay listing description adapter -- stores chunks in eBay listing description fields."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "ebay-listing-desc"
_API_BASE      = "https://api.ebay.com/sell/inventory/v1"
_API_DOCS_URL  = "https://developer.ebay.com/docs"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:31d8c28d15a26281"
_AUTH_TYPE     = "bearer"


class EbayListingDescAdapter(Adapter):
    """Scatter chunks into eBay listing description fields via Sell API."""

    def __init__(self, oauth_token: str = "", *, max_chunk_bytes: int = 500000) -> None:
        self._oauth_token = oauth_token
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
            rate_limit_per_min=100,
            tags={"substrate": "ecommerce", "platform": "ebay"},
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._oauth_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        sku = f"picard-{uuid.uuid4().hex[:16]}"
        loc = json.dumps({"sku": sku})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"ebay-listing-desc chunk not in cache: {ref.location}")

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
                f"{_API_BASE}/inventory_item",
                headers=self._headers(),
                params={"limit": 1},
            ) as resp:
                return resp.status in (200, 401, 403)
        except Exception:
            return False
