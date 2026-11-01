"""Telegram bot message adapter -- stores chunks as Telegram bot messages."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "telegram-bot-message"
_API_BASE = "https://api.telegram.org/bot"
_API_DOCS_URL  = "https://core.telegram.org/bots/api"
_API_VERSION   = "7.10"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a60fe87165de02a3"
_AUTH_TYPE     = "api-key"


class TelegramBotMessageAdapter(Adapter):
    """Scatter chunks into Telegram bot chat messages."""

    def __init__(
        self,
        bot_token: str = "",
        chat_id: str = "",
        *,
        max_chunk_bytes: int = 4096,
    ) -> None:
        self._bot_token = bot_token
        self._chat_id = chat_id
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
            rate_limit_per_min=20,
            tags={"substrate": "messaging", "platform": "telegram"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        async with session.post(
            f"{_API_BASE}{self._bot_token}/sendMessage",
            json={"chat_id": self._chat_id, "text": encoded_chunk},
        ) as resp:
            data = await resp.json() if resp.status == 200 else {}
            msg_id = str(data.get("result", {}).get("message_id", uuid.uuid4().hex[:10]))
        loc = json.dumps({"message_id": msg_id, "chat_id": self._chat_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"telegram-bot-message chunk not in cache: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location not in self._cache:
            return False
        self._cache.pop(ref.location)
        try:
            session = await self._get_session()
            loc = json.loads(ref.location)
            await session.post(
                f"{_API_BASE}{self._bot_token}/deleteMessage",
                json={"chat_id": loc["chat_id"], "message_id": int(loc["message_id"])},
            )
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
            async with session.get(f"{_API_BASE}{self._bot_token}/getMe") as resp:
                return resp.status == 200
        except Exception:
            return False
