"""Zulip stream message adapter -- stores chunks as Zulip stream messages."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "zulip-message"
_API_DOCS_URL  = "https://zulip.com/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:7e5343e24a3f359c"
_AUTH_TYPE     = "basic"


class ZulipMessageAdapter(Adapter):
    """Scatter chunks into Zulip stream messages."""

    def __init__(
        self,
        base_url: str = "https://zulip.example.com",
        email: str = "",
        api_key: str = "",
        stream: str = "general",
        topic: str = "picard",
        *,
        max_chunk_bytes: int = 10000,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._email = email
        self._api_key = api_key
        self._stream = stream
        self._topic = topic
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
            tags={"substrate": "messaging", "platform": "zulip"},
        )

    def _auth(self):
        import aiohttp
        return aiohttp.BasicAuth(self._email, self._api_key)

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        async with session.post(
            f"{self._base_url}/api/v1/messages",
            auth=self._auth(),
            data={
                "type": "stream",
                "to": self._stream,
                "topic": self._topic,
                "content": encoded_chunk,
            },
        ) as resp:
            data = await resp.json() if resp.status == 200 else {}
            msg_id = str(data.get("id", uuid.uuid4().hex[:10]))
        loc = json.dumps({"message_id": msg_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        msg_id = json.loads(ref.location)["message_id"]
        async with session.get(
            f"{self._base_url}/api/v1/messages/{msg_id}",
            auth=self._auth(),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data.get("message", {}).get("content", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        self._cache.pop(ref.location, None)
        try:
            session = await self._get_session()
            msg_id = json.loads(ref.location)["message_id"]
            async with session.delete(
                f"{self._base_url}/api/v1/messages/{msg_id}",
                auth=self._auth(),
            ) as resp:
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
            async with session.get(
                f"{self._base_url}/api/v1/server_settings",
            ) as resp:
                return resp.status == 200
        except Exception:
            return False
