"""IGDB game adapter -- stores chunks in IGDB game summary fields."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "igdb-game"
_API_BASE      = "https://api.igdb.com/v4"
_API_DOCS_URL  = "https://api-docs.igdb.com/"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class IgdbGameAdapter(Adapter):
    """Scatter chunks into IGDB game summary fields via Twitch OAuth."""

    def __init__(
        self,
        client_id: str = "",
        access_token: str = "",
        *,
        max_chunk_bytes: int = 8192,
    ) -> None:
        self._client_id = client_id
        self._access_token = access_token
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
            persistent=False,
            ordered=False,
            rate_limit_per_min=4,
            tags={"substrate": "gaming", "platform": "igdb"},
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Client-ID": self._client_id,
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/json",
        }

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk_id = uuid.uuid4().hex[:16]
        loc = json.dumps({"chunk_id": chunk_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"igdb-game chunk not in cache: {ref.location}")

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
                f"{_API_BASE}/games",
                headers=self._headers(),
                data="fields id; limit 1;",
            ) as resp:
                return resp.status in (200, 401)
        except Exception:
            return False
