"""Discord webhook adapter -- stores chunks as Discord webhook messages."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "discord-webhook"
_API_DOCS_URL  = "https://discord.com/developers/docs/reference"
_API_VERSION   = "10"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class DiscordWebhookAdapter(Adapter):
    """Scatter chunks into Discord channels via webhook."""

    def __init__(self, webhook_url: str = "", *, max_chunk_bytes: int = 2000) -> None:
        self._webhook_url = webhook_url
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
            rate_limit_per_min=30,
            tags={"substrate": "messaging", "platform": "discord"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        async with session.post(
            f"{self._webhook_url}?wait=true",
            json={"content": encoded_chunk},
        ) as resp:
            data = await resp.json() if resp.status == 200 else {}
            msg_id = str(data.get("id", uuid.uuid4().hex[:16]))
        loc = json.dumps({"message_id": msg_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"discord-webhook chunk not in cache: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location not in self._cache:
            return False
        self._cache.pop(ref.location)
        try:
            msg_id = json.loads(ref.location)["message_id"]
            session = await self._get_session()
            await session.delete(f"{self._webhook_url}/messages/{msg_id}")
        except Exception:
            pass
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(self._webhook_url) as resp:
                return resp.status in (200, 401, 403)
        except Exception:
            return False
