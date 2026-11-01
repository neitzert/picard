"""Telegram Bot caption adapter -- stores chunks in photo captions via Bot API."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "telegram-bot-caption"
_BASE = "https://api.telegram.org"
_API_DOCS_URL  = "https://core.telegram.org/bots/api"
_API_VERSION   = "7.10"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a60fe87165de02a3"
_AUTH_TYPE     = "api-key"

# Minimal 1x1 transparent PNG
_PNG_1X1 = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
    b"\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _manifest_from(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class TelegramBotCaptionAdapter(Adapter):
    """Stores chunks as photo captions (distinct substrate from message text)."""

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
            max_chunk_bytes=1024,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "telegram-photo-caption", "requires": "aiohttp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from(encoded_chunk)
        loc: dict = {"token": token, "manifest_id": manifest_id}
        self._reg[token] = {"chunk": encoded_chunk, "manifest_id": manifest_id}
        if self._token and self._chat_id:
            import aiohttp
            sess = await self._sess()
            form = aiohttp.FormData()
            form.add_field("chat_id", self._chat_id)
            form.add_field("caption", f"PICARD:{token}\n{encoded_chunk}")
            form.add_field("photo", _PNG_1X1, filename="p.png", content_type="image/png")
            async with sess.post(self._url("sendPhoto"), data=form) as r:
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
        return [
            StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": t, "manifest_id": manifest_id}),
            )
            for t, e in self._reg.items()
            if e["manifest_id"] == manifest_id
        ]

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
