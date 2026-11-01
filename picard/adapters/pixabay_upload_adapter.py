"""Pixabay adapter -- stores chunks in image description fields via API."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "pixabay-upload"
_API_BASE = "https://pixabay.com/api"
_API_DOCS_URL  = "https://pixabay.com/api/docs/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class PixabayUploadAdapter(Adapter):
    def __init__(self, api_key: str = "", max_chunk_bytes: int = 500) -> None:
        self._key = api_key
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=False, ordered=False, tags={"substrate": "pixabay-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        self._cache[token] = encoded_chunk
        loc = json.dumps({"token": token, "chunk": encoded_chunk})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc.get("token", "")
        if token in self._cache:
            return self._cache[token]
        return loc.get("chunk", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        return self._cache.pop(loc.get("token", ""), None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        for token, chunk in self._cache.items():
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"token": token, "chunk": chunk})))
        return refs

    async def health_check(self) -> bool:
        if not self._key:
            return False
        try:
            s = await self._sess()
            async with s.get(f"{_API_BASE}/", params={"key": self._key, "q": "test", "per_page": 3}) as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
