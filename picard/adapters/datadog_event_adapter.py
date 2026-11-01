"""Datadog event adapter -- stores chunks as Datadog event body text."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "datadog-event"
_API_DOCS_URL  = "https://docs.datadoghq.com/api/latest/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:4021b00df5e14f53"
_AUTH_TYPE     = "api-key"
_API_BASE = "https://api.datadoghq.com/api/v1"


class DatadogEventAdapter(Adapter):
    """Scatter chunks into Datadog event body fields."""

    def __init__(
        self,
        api_key: str = "",
        app_key: str = "",
        *,
        site: str = "datadoghq.com",
        max_chunk_bytes: int = 4000,
    ) -> None:
        self._api_key = api_key
        self._app_key = app_key
        self._base = f"https://api.{site}/api/v1"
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
            rate_limit_per_min=300,
            tags={"substrate": "devops", "platform": "datadog"},
        )

    def _headers(self) -> dict[str, str]:
        return {
            "DD-API-KEY": self._api_key,
            "DD-APPLICATION-KEY": self._app_key,
            "Content-Type": "application/json",
        }

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        event_id = uuid.uuid4().hex[:16]
        async with session.post(
            f"{self._base}/events",
            headers=self._headers(),
            json={
                "title": f"picard-{event_id[:8]}",
                "text": encoded_chunk,
                "alert_type": "info",
                "tags": [f"picard:chunk", f"chunk_id:{event_id}"],
            },
        ) as resp:
            data = await resp.json() if resp.status in (200, 202) else {}
            server_id = str(data.get("event", {}).get("id", event_id))
        loc = json.dumps({"event_id": server_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        event_id = json.loads(ref.location)["event_id"]
        async with session.get(f"{self._base}/events/{event_id}", headers=self._headers()) as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data.get("event", {}).get("text", "")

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
            async with session.get(f"{self._base}/validate", headers=self._headers()) as resp:
                return resp.status in (200, 403)
        except Exception:
            return False
