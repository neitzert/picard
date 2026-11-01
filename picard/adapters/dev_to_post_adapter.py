"""DEV.to adapter -- stores chunks in article body drafts."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "devto-post"
_API_BASE = "https://dev.to/api"
_API_DOCS_URL  = "https://developers.forem.com/api/v1"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class DevToPostAdapter(Adapter):
    def __init__(self, api_key: str = "", max_chunk_bytes: int = 65536) -> None:
        self._key = api_key
        self._max = max_chunk_bytes
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"api-key": self._key, "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "devto-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{_API_BASE}/articles", json={"article": {"title": f"picard-{token}", "body_markdown": encoded_chunk, "published": False, "tags": ["picard"]}}) as r:
            r.raise_for_status()
            data = await r.json()
            article_id = data["id"]
        loc = json.dumps({"article_id": article_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.get(f"{_API_BASE}/articles/me/unpublished?per_page=30") as r:
            r.raise_for_status()
            articles = await r.json()
        for a in articles:
            if str(a.get("id")) == str(loc["article_id"]):
                return a.get("body_markdown", "")
        async with s.get(f"{_API_BASE}/articles/{loc['article_id']}") as r:
            r.raise_for_status()
            data = await r.json()
        return data.get("body_markdown", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.delete(f"{_API_BASE}/articles/{loc['article_id']}") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        s = await self._sess()
        refs: list[StoredChunkRef] = []
        async with s.get(f"{_API_BASE}/articles/me/unpublished?per_page=1000") as r:
            if r.status != 200:
                return refs
            articles = await r.json()
        for a in articles:
            if manifest_id in (a.get("body_markdown") or ""):
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"article_id": a["id"]})))
        return refs

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{_API_BASE}/users/me") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
