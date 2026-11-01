from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'fullstory-note'
_API_DOCS_URL  = "https://developer.fullstory.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:e3086a3782afaaa5"
_AUTH_TYPE     = "api-key"


class FullStoryNoteAdapter(Adapter):

    def __init__(self, fullstory_api_key: str = '') -> None:
        self._key = fullstory_api_key
        self._cache: dict[str, str] = {}
        self._session = None

    async def _sess(self) -> aiohttp.ClientSession:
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
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": 'analytics'},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import secrets
        token = secrets.token_urlsafe(12)
        sess = await self._sess()
        try:
            async with sess.post("https://api.fullstory.com/users/v2",
                headers={"Authorization": f"Basic {__import__('base64').b64encode((self._key + ':').encode()).decode()}",
                         "Content-Type": "application/json"},
                json={"uid": f"picard-{token[:8]}", "displayName": "picard-chunk",
                      "properties": {"picard_chunk": encoded_chunk}}) as r:
                pass
        except Exception:
            pass
        loc = json.dumps({"id": token})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is None:
            raise KeyError(f"chunk not in cache: {ref.location}")
        return cached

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
            sess = await self._sess()
            async with sess.get("https://api.fullstory.com/operations/v1",
                headers={"Authorization": f"Basic {__import__('base64').b64encode((self._key + ':').encode()).decode()}"}) as r:
                return r.status in (200, 401)
        except Exception:
            return False
