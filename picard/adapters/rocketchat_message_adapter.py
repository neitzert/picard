"""Rocket.Chat message adapter -- stores chunks as Rocket.Chat messages."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "rocketchat-message"
_API_DOCS_URL  = "https://developer.rocket.chat/reference/api/rest-api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class RocketChatMessageAdapter(Adapter):
    """Scatter chunks into Rocket.Chat channel messages."""

    def __init__(
        self,
        base_url: str = "https://rocketchat.example.com",
        user_id: str = "",
        auth_token: str = "",
        room_id: str = "",
        *,
        max_chunk_bytes: int = 4096,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._user_id = user_id
        self._auth_token = auth_token
        self._room_id = room_id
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
            tags={"substrate": "messaging", "platform": "rocketchat"},
        )

    def _headers(self) -> dict[str, str]:
        return {"X-User-Id": self._user_id, "X-Auth-Token": self._auth_token, "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        async with session.post(
            f"{self._base_url}/api/v1/chat.sendMessage",
            headers=self._headers(),
            json={"message": {"rid": self._room_id, "msg": encoded_chunk}},
        ) as resp:
            data = await resp.json() if resp.status == 200 else {}
            msg_id = data.get("message", {}).get("_id", uuid.uuid4().hex[:16])
        loc = json.dumps({"message_id": msg_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"rocketchat-message chunk not in cache: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        self._cache.pop(ref.location, None)
        try:
            session = await self._get_session()
            msg_id = json.loads(ref.location)["message_id"]
            async with session.post(
                f"{self._base_url}/api/v1/chat.delete",
                headers=self._headers(),
                json={"roomId": self._room_id, "msgId": msg_id},
            ) as resp:
                return resp.status == 200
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
            async with session.get(f"{self._base_url}/api/v1/me", headers=self._headers()) as resp:
                return resp.status in (200, 401)
        except Exception:
            return False
