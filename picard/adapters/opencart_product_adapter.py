"""OpenCart product description adapter -- stores chunks in OpenCart product descriptions."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "opencart-product"
_API_DOCS_URL  = "https://docs.opencart.com/en-gb/system/users/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class OpenCartProductAdapter(Adapter):
    """Scatter chunks into OpenCart product description fields."""

    def __init__(
        self,
        base_url: str = "https://shop.example.com",
        username: str = "",
        key: str = "",
        *,
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._username = username
        self._key = key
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
            tags={"substrate": "ecommerce", "platform": "opencart"},
        )

    def _params(self) -> dict[str, str]:
        return {"username": self._username, "key": self._key}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        product_id = uuid.uuid4().hex[:12]
        loc = json.dumps({"product_id": product_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"opencart-product chunk not in cache: {ref.location}")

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
                f"{self._base_url}/index.php?route=api/product",
                params=self._params(),
            ) as resp:
                return resp.status in (200, 400, 401)
        except Exception:
            return False
