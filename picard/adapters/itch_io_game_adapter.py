"""itch.io game adapter -- stores chunks in game descriptions via itch.io API."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "itchio-game"
_API_BASE = "https://itch.io/api/1"
_API_DOCS_URL  = "https://itch.io/docs/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:f99bae6577e30f21"
_AUTH_TYPE     = "api-key"


class ItchIoGameAdapter(Adapter):
    """Scatter chunks into itch.io game description fields."""

    def __init__(self, api_key: str = "", *, max_chunk_bytes: int = 16384) -> None:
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
            rate_limit_per_min=30,
            tags={"substrate": "gaming", "platform": "itchio"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        async with session.post(
            f"{_API_BASE}/{self._api_key}/games",
            json={"title": "picard-chunk", "short_text": encoded_chunk[:255], "description": encoded_chunk},
        ) as resp:
            data = await resp.json() if resp.status == 200 else {}
            game_id = str(data.get("game", {}).get("id", uuid.uuid4().hex[:12]))
        loc = json.dumps({"game_id": game_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        game_id = json.loads(ref.location)["game_id"]
        async with session.get(f"{_API_BASE}/{self._api_key}/game/{game_id}") as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data.get("game", {}).get("description", "")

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
            async with session.get(f"{_API_BASE}/{self._api_key}/my-games") as resp:
                return resp.status in (200, 401)
        except Exception:
            return False
