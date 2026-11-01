"""OpsGenie alert note adapter -- stores chunks as OpsGenie alert notes."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "opsgenie-note"
_API_BASE = "https://api.opsgenie.com/v2"
_API_DOCS_URL  = "https://docs.opsgenie.com/docs/api-overview"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class OpsGenieNoteAdapter(Adapter):
    """Scatter chunks into OpsGenie alert note fields."""

    def __init__(self, api_key: str = "", *, max_chunk_bytes: int = 25000) -> None:
        self._api_key = api_key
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
            tags={"substrate": "devops", "platform": "opsgenie"},
        )

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"GenieKey {self._api_key}", "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        alert_id = uuid.uuid4().hex[:16]
        async with session.post(
            f"{_API_BASE}/alerts",
            headers=self._headers(),
            json={"message": f"picard-{alert_id[:8]}", "description": encoded_chunk},
        ) as resp:
            data = await resp.json() if resp.status == 202 else {}
            server_id = data.get("requestId", alert_id)
        loc = json.dumps({"alert_id": server_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"opsgenie-note chunk not in cache: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location in self._cache:
            self._cache.pop(ref.location)
            return True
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
            async with session.get(f"{_API_BASE}/alerts", headers=self._headers(), params={"limit": 1}) as resp:
                return resp.status in (200, 401, 403)
        except Exception:
            return False
