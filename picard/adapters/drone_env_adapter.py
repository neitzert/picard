from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'drone-env'
_API_BASE = 'https://drone.example.com'
_API_DOCS_URL  = "https://docs.drone.io/api/overview/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class DroneEnvAdapter(Adapter):

    def __init__(
        self,
        server: str = "",
        token: str = "",
        repo_owner: str = "",
        repo_name: str = "",
    ) -> None:
        self._server = server.rstrip('/')
        self._token = token
        self._owner = repo_owner
        self._repo = repo_name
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
        secret_name = f"picard_{uuid.uuid4().hex[:8]}"
        async with sess.post(
            f"{self._server}/api/repos/{self._owner}/{self._repo}/secrets",
            headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"},
            json={"name": secret_name, "data": encoded_chunk, "pull_request": False},
        ) as resp:
            resp.raise_for_status()
        loc = json.dumps({"name": secret_name, "repo": f"{self._owner}/{self._repo}"})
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
            async with sess.get(f"{self._server}/api/user", headers={"Authorization": f"Bearer {self._token}"}) as r:
                return r.status == 200
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
