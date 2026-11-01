"""Slack message adapter -- stores chunks as Slack messages via Web API."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "slack-message"
_API_DOCS_URL  = "https://api.slack.com/web"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"
_API_BASE = "https://slack.com/api"


class SlackMessageAdapter(Adapter):
    """Scatter chunks into Slack channel messages via Web API."""

    def __init__(
        self,
        bot_token: str = "",
        channel: str = "",
        *,
        max_chunk_bytes: int = 4000,
    ) -> None:
        self._bot_token = bot_token
        self._channel = channel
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
            rate_limit_per_min=60,
            tags={"substrate": "messaging", "platform": "slack"},
        )

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._bot_token}", "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        async with session.post(
            f"{_API_BASE}/chat.postMessage",
            headers=self._headers(),
            json={"channel": self._channel, "text": encoded_chunk},
        ) as resp:
            data = await resp.json() if resp.status == 200 else {}
            ts = data.get("ts", uuid.uuid4().hex[:16])
            ch = data.get("channel", self._channel)
        loc = json.dumps({"ts": ts, "channel": ch})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        loc = json.loads(ref.location)
        async with session.get(
            f"{_API_BASE}/conversations.history",
            headers=self._headers(),
            params={"channel": loc["channel"], "latest": loc["ts"], "inclusive": True, "limit": 1},
        ) as resp:
            data = await resp.json()
            msgs = data.get("messages", [])
            if msgs:
                return msgs[0].get("text", "")
            raise KeyError(f"slack message not found: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location not in self._cache:
            return False
        self._cache.pop(ref.location)
        try:
            session = await self._get_session()
            loc = json.loads(ref.location)
            await session.post(
                f"{_API_BASE}/chat.delete",
                headers=self._headers(),
                json={"channel": loc["channel"], "ts": loc["ts"]},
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
            async with session.get(
                f"{_API_BASE}/auth.test",
                headers=self._headers(),
            ) as resp:
                data = await resp.json()
                return data.get("ok", False)
        except Exception:
            return False
