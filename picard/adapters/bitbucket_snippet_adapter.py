from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'bitbucket-snippet'
_API_BASE = 'https://api.bitbucket.org/2.0'


class BitbucketSnippetAdapter(Adapter):

    def __init__(
        self,
        username: str = "",
        app_password: str = "",
    ) -> None:
        self._user = username
        self._pwd = app_password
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
            rate_limit_per_min=60,
            tags={"substrate": "code-hosting"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import base64
        from aiohttp import FormData
        sess = await self._sess()
        creds = base64.b64encode(f"{self._user}:{self._pwd}".encode()).decode()
        form = FormData()
        form.add_field("title", "pchk")
        form.add_field("is_private", "true")
        form.add_field("file", encoded_chunk, filename="pchk.txt", content_type="text/plain")
        async with sess.post(
            f"{_API_BASE}/snippets",
            headers={"Authorization": f"Basic {creds}"},
            data=form,
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            snip_id = data.get("id", "")
        loc = f"bitbucket-snippet://{snip_id}"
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
            async with sess.get(f"{_API_BASE}/user", headers={"Authorization": f"Basic {creds}"}) as r:
                return r.status == 200
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
