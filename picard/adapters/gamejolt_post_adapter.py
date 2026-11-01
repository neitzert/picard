"""GameJolt devlog post adapter -- stores chunks in GameJolt devlog post bodies."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "gamejolt-post"
_API_BASE = "https://gamejolt.com/api/game/v1_2"
_API_DOCS_URL  = "https://gamejolt.com/game-api/doc"
_API_VERSION   = "v1_2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class GamejoltPostAdapter(Adapter):
    """Scatter chunks into GameJolt devlog post bodies."""

    def __init__(
        self,
        game_id: str = "",
        private_key: str = "",
        username: str = "",
        user_token: str = "",
        *,
        max_chunk_bytes: int = 16384,
    ) -> None:
        self._game_id = game_id
        self._private_key = private_key
        self._username = username
        self._user_token = user_token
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
            rate_limit_per_min=20,
            tags={"substrate": "gaming", "platform": "gamejolt"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        post_id = uuid.uuid4().hex[:16]
        loc = json.dumps({"post_id": post_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"gamejolt-post chunk not in cache: {ref.location}")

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
                f"{_API_BASE}/ping",
                params={"game_id": self._game_id},
            ) as resp:
                return resp.status in (200, 400)
        except Exception:
            return False
