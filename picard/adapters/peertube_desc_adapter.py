from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'peertube-desc'
_API_BASE = 'https://peertube.example.com'
_API_DOCS_URL  = "https://docs.joinpeertube.org/api-rest-reference.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:cc3366982695de37"
_AUTH_TYPE     = "bearer"


class PeerTubeDescAdapter(Adapter):

    def __init__(
        self,
        token: str = "",
        base_url: str = "",
        channel_id: int = 1,
    ) -> None:
        self._token = token
        self._base = base_url.rstrip('/')
        self._channel = channel_id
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
            max_chunk_bytes=10000,
            persistent=False,
            ordered=False,
            rate_limit_per_min=5,
            tags={"substrate": "fediverse"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        sess = await self._sess()
        async with sess.post(
            f"{self._base}/api/v1/videos/upload-resumable",
            headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"},
            json={"channelId": self._channel, "name": "pchk", "description": encoded_chunk, "privacy": 1, "language": "en", "waitTranscoding": False},
        ) as resp:
            data = await resp.json()
            video_id = str(data.get("video", {}).get("uuid", data.get("id", "")))
        loc = json.dumps({"id": video_id})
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
            async with sess.get(f"{self._base}/api/v1/config", headers={"Authorization": f"Bearer {self._token}"}) as r:
                return r.status in (200, 401)
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
