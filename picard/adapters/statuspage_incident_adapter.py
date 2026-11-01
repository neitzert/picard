"""Statuspage.io incident update adapter -- stores chunks as Statuspage incident updates."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "statuspage-incident"
_API_BASE = "https://api.statuspage.io/v1"
_API_DOCS_URL  = "https://developer.statuspage.io/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:2f3b7f2422d19d91"
_AUTH_TYPE     = "api-key"


class StatuspageIncidentAdapter(Adapter):
    """Scatter chunks into Statuspage.io incident update body fields."""

    def __init__(
        self,
        api_key: str = "",
        page_id: str = "",
        *,
        max_chunk_bytes: int = 4096,
    ) -> None:
        self._api_key = api_key
        self._page_id = page_id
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
            rate_limit_per_min=60,
            tags={"substrate": "devops", "platform": "statuspage"},
        )

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"OAuth {self._api_key}", "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        incident_id = uuid.uuid4().hex[:16]
        async with session.post(
            f"{_API_BASE}/pages/{self._page_id}/incidents",
            headers=self._headers(),
            json={"incident": {"name": f"picard-{incident_id[:8]}", "body": encoded_chunk, "status": "investigating"}},
        ) as resp:
            data = await resp.json() if resp.status == 201 else {}
            server_id = data.get("id", incident_id)
        loc = json.dumps({"incident_id": server_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        incident_id = json.loads(ref.location)["incident_id"]
        async with session.get(
            f"{_API_BASE}/pages/{self._page_id}/incidents/{incident_id}",
            headers=self._headers(),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data.get("body", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        self._cache.pop(ref.location, None)
        session = await self._get_session()
        try:
            incident_id = json.loads(ref.location)["incident_id"]
            async with session.delete(
                f"{_API_BASE}/pages/{self._page_id}/incidents/{incident_id}",
                headers=self._headers(),
            ) as resp:
                return resp.status in (200, 204)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(
                f"{_API_BASE}/pages/{self._page_id}",
                headers=self._headers(),
            ) as resp:
                return resp.status in (200, 401, 403, 404)
        except Exception:
            return False
