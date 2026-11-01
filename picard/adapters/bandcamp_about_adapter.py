"""Bandcamp adapter -- stores chunks in artist bio / album description fields."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "bandcamp-about"
_API_BASE = "https://bandcamp.com"
_API_DOCS_URL  = "https://bandcamp.com/developer"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:cfa79a1961b6a4d2"
_AUTH_TYPE     = "api-key"


class BandcampAboutAdapter(Adapter):
    def __init__(self, api_key: str = "", band_id: str = "", max_chunk_bytes: int = 5000) -> None:
        self._key = api_key
        self._band_id = band_id
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "bandcamp-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{_API_BASE}/api/band/3/data_for_band_admin", data={"key": self._key, "band_id": self._band_id, "about": encoded_chunk}) as r:
            r.raise_for_status()
            data = await r.json()
        loc = json.dumps({"band_id": self._band_id, "token": token})
        self._cache[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc.get("token", "")
        if token in self._cache:
            return self._cache[token]
        s = await self._sess()
        async with s.post(f"{_API_BASE}/api/band/3/band_details", data={"key": self._key, "band_id": self._band_id}) as r:
            r.raise_for_status()
            data = await r.json()
        return data.get("about", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc.get("token", "")
        return self._cache.pop(token, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        for token, chunk in self._cache.items():
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"band_id": self._band_id, "token": token})))
        return refs

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.post(f"{_API_BASE}/api/band/3/band_details", data={"key": self._key, "band_id": self._band_id}) as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
