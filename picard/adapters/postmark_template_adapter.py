from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'postmark-template'
_API_BASE = 'https://api.postmarkapp.com'
_API_DOCS_URL  = "https://postmarkapp.com/developer/api/templates"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class PostmarkTemplateAdapter(Adapter):

    def __init__(
        self,
        server_token: str = "",
    ) -> None:
        self._token = server_token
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
            max_chunk_bytes=100000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"substrate": "email"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        sess = await self._sess()
        async with sess.post(
            f"{_API_BASE}/templates",
            headers={"X-Postmark-Server-Token": self._token, "Content-Type": "application/json", "Accept": "application/json"},
            json={"Name": "pchk", "Subject": "pchk", "TextBody": encoded_chunk, "HtmlBody": f"<pre>{encoded_chunk}</pre>"},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            tmpl_id = str(data.get("TemplateId", ""))
        loc = json.dumps({"id": tmpl_id})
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
            async with sess.get(f"{_API_BASE}/server", headers={"X-Postmark-Server-Token": self._token, "Accept": "application/json"}) as r:
                return r.status == 200
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
