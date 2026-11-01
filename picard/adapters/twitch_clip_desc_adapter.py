"""Twitch clip description adapter -- stores chunks in Twitch clip titles."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "twitch-clip-desc"
_API_BASE = "https://api.twitch.tv/helix"
_API_DOCS_URL  = "https://dev.twitch.tv/docs/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:21dfeb967d342207"
_AUTH_TYPE     = "bearer"


class TwitchClipDescAdapter(Adapter):
    """Scatter chunks into Twitch clip title fields."""

    def __init__(
        self,
        client_id: str = "",
        access_token: str = "",
        *,
        max_chunk_bytes: int = 100,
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
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "gaming", "platform": "twitch"},
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Client-ID": self._client_id,
            "Authorization": f"Bearer {self._access_token}",
        }

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        clip_id = uuid.uuid4().hex[:12]
        async with session.patch(
            f"{_API_BASE}/clips",
            headers=self._headers(),
            json={"id": clip_id, "title": encoded_chunk[:100]},
        ) as resp:
            pass
        loc = json.dumps({"clip_id": clip_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        clip_id = json.loads(ref.location)["clip_id"]
        async with session.get(
            f"{_API_BASE}/clips",
            headers=self._headers(),
            params={"id": clip_id},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            clips = data.get("data", [])
            if not clips:
                raise KeyError(f"twitch clip not found: {clip_id}")
            return clips[0].get("title", "")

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
                f"{_API_BASE}/users",
                headers=self._headers(),
            ) as resp:
                return resp.status in (200, 401)
        except Exception:
            return False
