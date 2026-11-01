"""Mattermost post adapter -- stores chunks as Mattermost channel posts."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "mattermost-post"
_API_DOCS_URL  = "https://api.mattermost.com/"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class MattermostPostAdapter(Adapter):
    """Scatter chunks into Mattermost channel posts."""

    def __init__(
        self,
        base_url: str = "https://mattermost.example.com",
        token: str = "",
        channel_id: str = "",
        *,
        max_chunk_bytes: int = 16383,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._channel_id = channel_id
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
            ordered=True,
            rate_limit_per_min=100,
            tags={"substrate": "messaging", "platform": "mattermost"},
        )

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        async with session.post(
            f"{self._base_url}/api/v4/posts",
            headers=self._headers(),
            json={"channel_id": self._channel_id, "message": encoded_chunk},
        ) as resp:
            data = await resp.json() if resp.status == 201 else {}
            post_id = data.get("id", uuid.uuid4().hex[:16])
        loc = json.dumps({"post_id": post_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        post_id = json.loads(ref.location)["post_id"]
        async with session.get(f"{self._base_url}/api/v4/posts/{post_id}", headers=self._headers()) as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data.get("message", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        self._cache.pop(ref.location, None)
        try:
            session = await self._get_session()
            post_id = json.loads(ref.location)["post_id"]
            async with session.delete(f"{self._base_url}/api/v4/posts/{post_id}", headers=self._headers()) as resp:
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
            async with session.get(f"{self._base_url}/api/v4/users/me", headers=self._headers()) as resp:
                return resp.status in (200, 401)
        except Exception:
            return False
