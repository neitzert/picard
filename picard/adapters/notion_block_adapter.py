"""Notion text block adapter -- stores chunks as Notion text blocks in pages."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "notion-block"
_API_BASE      = "https://api.notion.com/v1"
_API_DOCS_URL  = "https://developers.notion.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:23d9fb5aed7bd97b"
_AUTH_TYPE     = "bearer"
_NOTION_VERSION = "2022-06-28"


class NotionBlockAdapter(Adapter):
    """Scatter chunks into Notion page text block children."""

    def __init__(
        self,
        token: str = "",
        parent_page_id: str = "",
        *,
        max_chunk_bytes: int = 2000,
    ) -> None:
        self._token = token
        self._parent_page_id = parent_page_id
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
            ordered=True,
            rate_limit_per_min=300,
            tags={"substrate": "productivity", "platform": "notion"},
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._token}",
            "Notion-Version": _NOTION_VERSION,
            "Content-Type": "application/json",
        }

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        async with session.patch(
            f"{_API_BASE}/blocks/{self._parent_page_id}/children",
            headers=self._headers(),
            json={
                "children": [{
                    "object": "block",
                    "type": "paragraph",
                    "paragraph": {
                        "rich_text": [{"type": "text", "text": {"content": encoded_chunk[:2000]}}]
                    },
                }]
            },
        ) as resp:
            data = await resp.json() if resp.status == 200 else {}
            blocks = data.get("results", [])
            block_id = blocks[0].get("id", uuid.uuid4().hex) if blocks else uuid.uuid4().hex
        loc = json.dumps({"block_id": block_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        block_id = json.loads(ref.location)["block_id"]
        async with session.get(f"{_API_BASE}/blocks/{block_id}", headers=self._headers()) as resp:
            resp.raise_for_status()
            data = await resp.json()
            rt = data.get("paragraph", {}).get("rich_text", [])
            return "".join(item.get("text", {}).get("content", "") for item in rt)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        self._cache.pop(ref.location, None)
        try:
            session = await self._get_session()
            block_id = json.loads(ref.location)["block_id"]
            async with session.delete(f"{_API_BASE}/blocks/{block_id}", headers=self._headers()) as resp:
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
            async with session.get(f"{_API_BASE}/users/me", headers=self._headers()) as resp:
                return resp.status in (200, 401)
        except Exception:
            return False
