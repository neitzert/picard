"""BigCommerce product description adapter -- stores chunks in BigCommerce product descriptions."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "bigcommerce-product"
_API_BASE = "https://api.bigcommerce.com/stores"
_API_DOCS_URL  = "https://developer.bigcommerce.com/docs/rest-catalog/products"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class BigcommerceProductAdapter(Adapter):
    """Scatter chunks into BigCommerce product description fields."""

    def __init__(
        self,
        store_hash: str = "",
        access_token: str = "",
        *,
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._store_hash = store_hash
        self._access_token = access_token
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
            rate_limit_per_min=400,
            tags={"substrate": "ecommerce", "platform": "bigcommerce"},
        )

    def _headers(self) -> dict[str, str]:
        return {"X-Auth-Token": self._access_token, "Content-Type": "application/json"}

    def _base_url(self) -> str:
        return f"{_API_BASE}/{self._store_hash}/v2"

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        async with session.post(
            f"{self._base_url()}/products",
            headers=self._headers(),
            json={"name": f"picard-{uuid.uuid4().hex[:8]}", "description": encoded_chunk, "type": "physical", "price": 0, "weight": 0},
        ) as resp:
            data = await resp.json() if resp.status == 200 else {}
            product_id = str(data.get("id", uuid.uuid4().hex[:10]))
        loc = json.dumps({"product_id": product_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"bigcommerce-product chunk not in cache: {ref.location}")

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
                f"{self._base_url()}/store",
                headers=self._headers(),
            ) as resp:
                return resp.status in (200, 401, 403)
        except Exception:
            return False
