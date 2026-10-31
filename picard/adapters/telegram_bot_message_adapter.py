"""Telegram Bot message adapter -- stores chunks as text messages via Bot API."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "telegram-bot-message"
_BASE = "https://api.telegram.org"


def _manifest_from(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class TelegramBotMessageAdapter(Adapter):
    """Stores chunks as Telegram text messages with a picard prefix tag."""

    def __init__(self, *, bot_token: str = "", chat_id: str = "") -> None:
        self._token = bot_token
        self._chat_id = chat_id
        self._reg: dict[str, dict] = {}
        self._session = None

    def _url(self, method: str) -> str:
        return f"{_BASE}/bot{self._token}/{method}"

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=4096,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "telegram-message", "requires": "aiohttp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from(encoded_chunk)
        loc: dict = {"token": token, "manifest_id": manifest_id}
        self._reg[token] = {"chunk": encoded_chunk, "manifest_id": manifest_id}
        if self._token and self._chat_id:
            sess = await self._sess()
            text = f"#picard_{manifest_id}\nPICARD:{token}\n{encoded_chunk}"
            async with sess.post(self._url("sendMessage"), json={
                "chat_id": self._chat_id,
                "text": text,
                "disable_notification": True,
            }) as r:
                data = await r.json()
                if data.get("ok"):
                    loc["message_id"] = data["result"]["message_id"]
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps(loc))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]["chunk"]
        raise KeyError(f"chunk {token} not found")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        existed = token in self._reg
        self._reg.pop(token, None)
        if self._token and self._chat_id and "message_id" in loc:
            sess = await self._sess()
            async with sess.post(self._url("deleteMessage"), json={
                "chat_id": self._chat_id,
                "message_id": loc["message_id"],
            }):
                pass
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, entry in self._reg.items():
            if entry["manifest_id"] == manifest_id:
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "manifest_id": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            sess = await self._sess()
            async with sess.get(self._url("getMe")) as r:
                data = await r.json()
                return data.get("ok", False)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
