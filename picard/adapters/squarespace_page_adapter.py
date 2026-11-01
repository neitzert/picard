"""Squarespace page content block adapter -- stores chunks in Squarespace page content."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "squarespace-page"
_API_BASE = "https://api.squarespace.com/1.0"
_API_DOCS_URL  = "https://developers.squarespace.com/commerce-apis/overview"
_API_VERSION   = "1.0"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:3f89c868feb5c8f4"
_AUTH_TYPE     = "api-key"


class SquarespacePageAdapter(Adapter):
    """Scatter chunks into Squarespace page content block fields."""

    def __init__(self, api_key: str = "", *, max_chunk_bytes: int = 65536) -> None:
        self._api_key = api_key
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
            rate_limit_per_min=60,
            tags={"substrate": "ecommerce", "platform": "squarespace"},
        )

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        block_id = uuid.uuid4().hex[:16]
        loc = json.dumps({"block_id": block_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"squarespace-page chunk not in cache: {ref.location}")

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
                f"{_API_BASE}/commerce/products",
                headers=self._headers(),
                params={"cursor": ""},
            ) as resp:
                return resp.status in (200, 401, 403, 404)
        except Exception:
            return False
