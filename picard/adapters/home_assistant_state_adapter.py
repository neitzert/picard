"""Home Assistant state adapter -- stores chunks as Home Assistant entity state values."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "home-assistant-state"
_API_DOCS_URL  = "https://developers.home-assistant.io/docs/api/rest/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class HomeAssistantStateAdapter(Adapter):
    """Scatter chunks into Home Assistant entity state attributes via REST API."""

    def __init__(
        self,
        base_url: str = "http://homeassistant.local:8123",
        token: str = "",
        *,
        entity_prefix: str = "input_text.picard",
        max_chunk_bytes: int = 255,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._entity_prefix = entity_prefix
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
            tags={"substrate": "iot", "platform": "homeassistant"},
        )

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    def _entity_id(self, chunk_id: str) -> str:
        return f"{self._entity_prefix}_{chunk_id[:8]}"

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        chunk_id = uuid.uuid4().hex
        entity_id = self._entity_id(chunk_id)
        async with session.post(
            f"{self._base_url}/api/states/{entity_id}",
            headers=self._headers(),
            json={"state": encoded_chunk[:255], "attributes": {"picard_chunk": encoded_chunk}},
        ) as resp:
            pass
        loc = json.dumps({"entity_id": entity_id, "chunk_id": chunk_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        entity_id = json.loads(ref.location)["entity_id"]
        async with session.get(
            f"{self._base_url}/api/states/{entity_id}",
            headers=self._headers(),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            attrs = data.get("attributes", {})
            return attrs.get("picard_chunk", data.get("state", ""))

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
            async with session.get(
                f"{self._base_url}/api/",
                headers=self._headers(),
            ) as resp:
                return resp.status in (200, 401)
        except Exception:
            return False
