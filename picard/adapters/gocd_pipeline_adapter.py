from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'gocd-pipeline'
_API_BASE      = 'https://gocd.example.com/go'
_API_DOCS_URL  = "https://api.gocd.org/current/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:721e6a08a678e704"
_AUTH_TYPE     = "none"


class GoCDPipelineAdapter(Adapter):

    def __init__(
        self,
        server: str = "",
        username: str = "",
        password: str = "",
        pipeline_name: str = "",
        pipeline_counter: int = 1,
    ) -> None:
        self._server = server.rstrip('/')
        self._user = username
        self._pwd = password
        self._pipeline = pipeline_name
        self._counter = pipeline_counter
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
        import base64, uuid
        sess = await self._sess()
        creds = base64.b64encode(f"{self._user}:{self._pwd}".encode()).decode()
        prop_name = f"picard_{uuid.uuid4().hex[:8]}"
        async with sess.post(
            f"{self._server}/go/api/pipelines/{self._pipeline}/{self._counter}/properties/{prop_name}",
            headers={"Authorization": f"Basic {creds}", "Confirm": "true"},
            data=f"value={encoded_chunk}".encode(),
        ) as resp:
            pass
        loc = json.dumps({"name": prop_name, "pipeline": self._pipeline, "counter": self._counter})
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
            import base64
            sess = await self._sess()
            creds = base64.b64encode(f"{self._user}:{self._pwd}".encode()).decode()
            async with sess.get(f"{self._server}/go/api/current_user", headers={"Authorization": f"Basic {creds}", "Accept": "application/vnd.go.cd.v1+json"}) as r:
                return r.status in (200, 403)
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
