"""Bitbucket snippet adapter -- stores chunks in Bitbucket Snippets."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "bitbucket-snippet"
_API_BASE = "https://api.bitbucket.org/2.0"
_API_DOCS_URL  = "https://developer.atlassian.com/cloud/bitbucket/rest/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class BitbucketSnippetAdapter(Adapter):
    def __init__(self, access_token: str = "", workspace: str = "", username: str = "", app_password: str = "", max_chunk_bytes: int = 65536) -> None:
        self._token = access_token or app_password
        self._workspace = workspace or username
        self._max = max_chunk_bytes
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"Authorization": f"Bearer {self._token}"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "bitbucket-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid, aiohttp
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        form = aiohttp.FormData()
        form.add_field("is_private", "true")
        form.add_field("title", f"picard-{token}")
        form.add_field("file", encoded_chunk, filename="chunk.txt", content_type="text/plain")
        async with s.post(f"{_API_BASE}/snippets/{self._workspace}", data=form) as r:
            r.raise_for_status()
            data = await r.json()
            snippet_id = data["id"]
        loc = json.dumps({"snippet_id": snippet_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.get(f"{_API_BASE}/snippets/{self._workspace}/{loc['snippet_id']}/files/chunk.txt") as r:
            r.raise_for_status()
            links = (await r.json()).get("links", {}).get("self", {}).get("href", "")
        async with s.get(links) as r2:
            r2.raise_for_status()
            return await r2.text()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.delete(f"{_API_BASE}/snippets/{self._workspace}/{loc['snippet_id']}") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{_API_BASE}/user") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
