from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'semaphore-env'
_API_BASE      = 'https://api.semaphoreci.com/v2'
_API_DOCS_URL  = "https://docs.semaphoreci.com/reference/api-v2-reference/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class SemaphoreEnvAdapter(Adapter):

    def __init__(
        self,
        api_token: str = "",
        org: str = "",
        project_id: str = "",
    ) -> None:
        self._token = api_token
        self._org = org
        self._project = project_id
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
            f"https://{self._org}.semaphoreci.com/api/v1alpha/secrets",
            headers={"Authorization": f"Token {self._token}", "Content-Type": "application/json"},
            json={"metadata": {"name": secret_name}, "data": {"env_vars": [{"name": "PICARD_CHUNK", "value": encoded_chunk}]}},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            sec_id = data.get("metadata", {}).get("id", secret_name)
        loc = json.dumps({"id": sec_id, "name": secret_name})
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
            async with sess.get(f"https://{self._org}.semaphoreci.com/api/v1alpha/self_hosted_agents_types", headers={"Authorization": f"Token {self._token}"}) as r:
                return r.status in (200, 404)
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
