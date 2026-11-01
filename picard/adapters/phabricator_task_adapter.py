from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'phabricator-task'
_API_BASE = 'https://phabricator.example.com/api'
_API_DOCS_URL  = "https://secure.phabricator.com/book/phabdev/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a9598080e4f96ce2"
_AUTH_TYPE     = "bearer"


class PhabricatorTaskAdapter(Adapter):

    def __init__(
        self,
        base_url: str = "",
        api_token: str = "",
    ) -> None:
        self._base = base_url.rstrip('/')
        self._token = api_token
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
            tags={"substrate": "code-review"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        from aiohttp import FormData
        sess = await self._sess()
        form = FormData()
        form.add_field("api.token", self._token)
        form.add_field("transactions[0][type]", "title")
        form.add_field("transactions[0][value]", "pchk")
        form.add_field("transactions[1][type]", "description")
        form.add_field("transactions[1][value]", encoded_chunk)
        async with sess.post(f"{self._base}/api/maniphest.edit", data=form) as resp:
            resp.raise_for_status()
            data = await resp.json()
            task_id = str(data.get("result", {}).get("object", {}).get("id", ""))
        loc = json.dumps({"id": task_id})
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
            from aiohttp import FormData
            sess = await self._sess()
            form = FormData()
            form.add_field("api.token", self._token)
            async with sess.post(f"{self._base}/api/user.whoami", data=form) as r:
                return r.status == 200
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
