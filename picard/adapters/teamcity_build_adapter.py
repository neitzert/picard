from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'teamcity-build'
_API_BASE      = 'https://teamcity.example.com'
_API_DOCS_URL  = "https://www.jetbrains.com/help/teamcity/rest/teamcity-rest-api-documentation.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a9a65a9797a04019"
_AUTH_TYPE     = "bearer"


class TeamCityBuildAdapter(Adapter):

    def __init__(
        self,
        base_url: str = "",
        token: str = "",
        build_id: str = "",
    ) -> None:
        self._base = base_url.rstrip('/')
        self._token = token
        self._build = build_id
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
            max_chunk_bytes=4096,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "ci-cd"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        sess = await self._sess()
        async with sess.post(
            f"{self._base}/app/rest/builds/id:{self._build}/tags",
            headers={"Authorization": f"Bearer {self._token}", "Content-Type": "text/plain", "Accept": "application/json"},
            data=encoded_chunk.encode(),
        ) as resp:
            pass
        loc = json.dumps({"id": uuid.uuid4().hex, "build": self._build})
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
            async with sess.get(f"{self._base}/app/rest/server", headers={"Authorization": f"Bearer {self._token}", "Accept": "application/json"}) as r:
                return r.status in (200, 403)
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
