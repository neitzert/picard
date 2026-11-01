"""Wix CMS collection item adapter -- stores chunks in Wix CMS collection items."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "wix-cms-item"
_API_BASE = "https://www.wixapis.com/wix-data/v2"
_API_DOCS_URL  = "https://dev.wix.com/api/rest/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class WixCmsItemAdapter(Adapter):
    """Scatter chunks into Wix CMS data collection items."""

    def __init__(
        self,
        site_id: str = "",
        api_key: str = "",
        collection_id: str = "PicardChunks",
        *,
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._site_id = site_id
        self._api_key = api_key
        self._collection_id = collection_id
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
            tags={"substrate": "ecommerce", "platform": "wix"},
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": self._api_key,
            "wix-site-id": self._site_id,
            "Content-Type": "application/json",
        }

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        item_id = uuid.uuid4().hex
        async with session.post(
            f"{_API_BASE}/items",
            headers=self._headers(),
            json={
                "dataCollectionId": self._collection_id,
                "dataItem": {"id": item_id, "data": {"chunk": encoded_chunk}},
            },
        ) as resp:
            data = await resp.json() if resp.status == 200 else {}
            server_id = data.get("dataItem", {}).get("id", item_id)
        loc = json.dumps({"item_id": server_id, "collection": self._collection_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        loc = json.loads(ref.location)
        async with session.get(
            f"{_API_BASE}/items/{loc['item_id']}",
            headers=self._headers(),
            params={"dataCollectionId": loc["collection"]},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data.get("dataItem", {}).get("data", {}).get("chunk", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        self._cache.pop(ref.location, None)
        try:
            session = await self._get_session()
            loc = json.loads(ref.location)
            async with session.delete(
                f"{_API_BASE}/items/{loc['item_id']}",
                headers=self._headers(),
                params={"dataCollectionId": loc["collection"]},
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
            async with session.post(
                f"{_API_BASE}/items/query",
                headers=self._headers(),
                json={"dataCollectionId": self._collection_id, "query": {"paging": {"limit": 1}}},
            ) as resp:
                return resp.status in (200, 401, 403)
        except Exception:
            return False
