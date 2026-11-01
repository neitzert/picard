from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'github-gist'
_API_BASE = 'https://api.github.com'
_API_DOCS_URL  = "https://docs.github.com/en/rest/gists"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class GistAdapter(Adapter):

    def __init__(
        self,
        token: str = "",
    ) -> None:
        self._token = token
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
            max_chunk_bytes=10485760,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "code-hosting"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        sess = await self._sess()
        async with sess.post(
            f"{_API_BASE}/gists",
            headers={"Authorization": f"token {self._token}", "Accept": "application/vnd.github+json"},
            json={"description": "pchk", "public": False, "files": {"pchk.txt": {"content": encoded_chunk}}},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            gist_id = data.get("id", "")
        loc = f"gist://{gist_id}"
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        gist_id = ref.location.removeprefix("gist://")
        sess = await self._sess()
        async with sess.get(
            f"{_API_BASE}/gists/{gist_id}",
            headers={"Authorization": f"token {self._token}", "Accept": "application/vnd.github+json"},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            files = data.get("files", {})
            if files:
                first = next(iter(files.values()))
                return first.get("content", "")
        raise KeyError(f"gist not found: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        try:
            gist_id = ref.location.removeprefix("gist://")
            sess = await self._sess()
            async with sess.delete(f"{_API_BASE}/gists/{gist_id}", headers={"Authorization": f"token {self._token}", "Accept": "application/vnd.github+json"}) as resp:
                self._cache.pop(ref.location, None)
                return resp.status in (204, 404)
        except Exception:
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
            async with sess.get(f"{_API_BASE}/user", headers={"Authorization": f"token {self._token}", "Accept": "application/vnd.github+json"}) as r:
                return r.status == 200
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
