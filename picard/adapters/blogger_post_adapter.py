"""Blogger adapter -- stores chunks in blog post content fields."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "blogger-post"
_API_BASE = "https://www.googleapis.com/blogger/v3"
_API_DOCS_URL  = "https://developers.google.com/blogger/docs/3.0/reference"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:5ddf529ec56325da"
_AUTH_TYPE     = "bearer"


class BloggerPostAdapter(Adapter):
    def __init__(self, access_token: str = "", blog_id: str = "", max_chunk_bytes: int = 65536) -> None:
        self._token = access_token
        self._blog_id = blog_id
        self._max = max_chunk_bytes
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"Authorization": f"Bearer {self._token}"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "blogger-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{_API_BASE}/blogs/{self._blog_id}/posts/", json={"kind": "blogger#post", "title": f"picard-{token}", "content": encoded_chunk, "labels": ["picard"]}, params={"isDraft": "true"}) as r:
            r.raise_for_status()
            data = await r.json()
            post_id = data["id"]
        loc = json.dumps({"post_id": post_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.get(f"{_API_BASE}/blogs/{self._blog_id}/posts/{loc['post_id']}") as r:
            r.raise_for_status()
            data = await r.json()
        return data.get("content", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.delete(f"{_API_BASE}/blogs/{self._blog_id}/posts/{loc['post_id']}") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        s = await self._sess()
        refs: list[StoredChunkRef] = []
        async with s.get(f"{_API_BASE}/blogs/{self._blog_id}/posts", params={"maxResults": 100, "labels": "picard", "status": "draft"}) as r:
            if r.status != 200:
                return refs
            data = await r.json()
        for post in data.get("items", []):
            if manifest_id in (post.get("content") or ""):
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"post_id": post["id"]})))
        return refs

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{_API_BASE}/blogs/{self._blog_id}") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
