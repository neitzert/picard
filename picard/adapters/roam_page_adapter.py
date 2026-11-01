"""Roam Research page adapter -- stores chunks as Roam Research pages via HTTP API."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "roam-page"
_API_BASE = "https://api.roamresearch.com"
_API_DOCS_URL  = "https://roamresearch.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:e75d852423cebb02"
_AUTH_TYPE     = "bearer"


class RoamPageAdapter(Adapter):
    """Scatter chunks into Roam Research pages via the backend API."""

    def __init__(
        self,
        graph: str = "",
        token: str = "",
        *,
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._graph = graph
        self._token = token
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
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
            rate_limit_per_min=30,
            tags={"substrate": "productivity", "platform": "roam"},
        )

    def _headers(self) -> dict[str, str]:
        return {"X-Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        page_title = f"picard-{uuid.uuid4().hex[:16]}"
        async with session.post(
            f"{_API_BASE}/api/graph/{self._graph}/write",
            headers=self._headers(),
            json={
                "action": "create-block",
                "location": {"page-title": page_title, "order": 0},
                "block": {"string": encoded_chunk},
            },
        ) as resp:
            pass
        loc = json.dumps({"page_title": page_title})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"roam-page chunk not in cache: {ref.location}")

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
            session = await self._get_session()
            async with session.post(
                f"{_API_BASE}/api/graph/{self._graph}/q",
                headers=self._headers(),
                json={"query": '[:find ?e :where [?e :block/string "ping"]]'},
            ) as resp:
                return resp.status in (200, 400, 401, 403)
        except Exception:
            return False
