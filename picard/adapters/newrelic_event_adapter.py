"""New Relic custom event adapter -- stores chunks as New Relic custom events."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "newrelic-event"
_INSIGHTS_BASE = "https://insights-collector.newrelic.com/v1/accounts"
_API_DOCS_URL  = "https://docs.newrelic.com/docs/data-apis/ingest-apis/event-api/introduction-event-api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class NewRelicEventAdapter(Adapter):
    """Scatter chunks into New Relic custom event attributes."""

    def __init__(
        self,
        account_id: str = "",
        insert_key: str = "",
        *,
        max_chunk_bytes: int = 4096,
    ) -> None:
        self._account_id = account_id
        self._insert_key = insert_key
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
            rate_limit_per_min=1000,
            tags={"substrate": "devops", "platform": "newrelic"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        event_id = uuid.uuid4().hex[:16]
        event = {
            "eventType": "PicardChunk",
            "chunk_id": event_id,
            "payload": encoded_chunk,
        }
        async with session.post(
            f"{_INSIGHTS_BASE}/{self._account_id}/events",
            headers={"X-Insert-Key": self._insert_key, "Content-Type": "application/json"},
            json=event,
        ) as resp:
            pass
        loc = json.dumps({"event_id": event_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"newrelic-event chunk not in cache: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return self._cache.pop(ref.location, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        return bool(self._account_id and self._insert_key)
