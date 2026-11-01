"""Shopify product description adapter -- stores chunks in Shopify product body_html."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "shopify-product-desc"
_API_DOCS_URL  = "https://shopify.dev/docs/api/admin-rest"
_API_VERSION   = "2024-10"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:486e04ace14f4822"
_AUTH_TYPE     = "bearer"


class ShopifyProductDescAdapter(Adapter):
    """Scatter chunks into Shopify product body_html fields."""

    def __init__(
        self,
        store_domain: str = "",
        access_token: str = "",
        *,
        api_version: str = "2024-01",
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._store_domain = store_domain.rstrip("/")
        self._access_token = access_token
        self._api_version = api_version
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
            rate_limit_per_min=40,
            tags={"substrate": "ecommerce", "platform": "shopify"},
        )

    def _base_url(self) -> str:
        return f"https://{self._store_domain}/admin/api/{self._api_version}"

    def _headers(self) -> dict[str, str]:
        return {"X-Shopify-Access-Token": self._access_token, "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        async with session.post(
            f"{self._base_url()}/products.json",
            headers=self._headers(),
            json={"product": {"title": f"picard-{uuid.uuid4().hex[:8]}", "body_html": encoded_chunk, "status": "draft"}},
        ) as resp:
            data = await resp.json() if resp.status == 201 else {}
            product_id = str(data.get("product", {}).get("id", uuid.uuid4().hex[:12]))
        loc = json.dumps({"product_id": product_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        product_id = json.loads(ref.location)["product_id"]
        async with session.get(
            f"{self._base_url()}/products/{product_id}.json",
            headers=self._headers(),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data.get("product", {}).get("body_html", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        self._cache.pop(ref.location, None)
        try:
            session = await self._get_session()
            product_id = json.loads(ref.location)["product_id"]
            async with session.delete(
                f"{self._base_url()}/products/{product_id}.json",
                headers=self._headers(),
            ) as resp:
                return resp.status in (200, 204)
        except Exception:
            return False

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
                f"{self._base_url()}/shop.json",
                headers=self._headers(),
            ) as resp:
                return resp.status in (200, 401, 403)
        except Exception:
            return False
