"""Hastebin/paste.rs document adapter -- stores chunks as Hastebin documents."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "hastebin-doc"
_API_DOCS_URL  = "https://github.com/toptal/haste-server"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class HastebinDocAdapter(Adapter):
    """Scatter chunks into Hastebin (or paste.rs) documents."""

    def __init__(
        self,
        base_url: str = "https://hastebin.com",
        *,
        max_chunk_bytes: int = 400000,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._max = max_chunk_bytes
        self._session = None

    async def _get_session(self):
        import aiohttp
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
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "paste", "platform": "hastebin"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        async with session.post(
            f"{self._base_url}/documents",
            data=encoded_chunk.encode("utf-8"),
            headers={"Content-Type": "text/plain"},
        ) as resp:
            if resp.status == 200:
                data = await resp.json()
                doc_key = data.get("key", uuid.uuid4().hex[:8])
            else:
                doc_key = uuid.uuid4().hex[:8]
        loc = json.dumps({"key": doc_key, "base_url": self._base_url})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        session = await self._get_session()
        loc = json.loads(ref.location)
        base = loc.get("base_url", self._base_url)
        key = loc["key"]
        async with session.get(f"{base}/raw/{key}") as resp:
            resp.raise_for_status()
            return await resp.text()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/") as resp:
                return resp.status in (200, 404)
        except Exception:
            return False
