"""Discord DM adapter -- stores chunks as Discord direct messages (distinct from forum/thread adapters)."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "discord-dm"
_BASE          = "https://discord.com/api/v10"
_API_DOCS_URL  = "https://discord.com/developers/docs/reference"
_API_VERSION   = "10"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _manifest_from(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class DiscordDmAdapter(Adapter):
    """Stores chunks as Discord DM messages to a specific user."""

    def __init__(self, *, bot_token: str = "", user_id: str = "") -> None:
        self._token = bot_token
        self._user_id = user_id
        self._dm_channel_id: str = ""
        self._reg: dict[str, dict] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def _headers(self) -> dict:
        return {"Authorization": f"Bot {self._token}"}

    async def _get_dm_channel(self) -> str:
        if self._dm_channel_id:
            return self._dm_channel_id
        sess = await self._sess()
        async with sess.post(
            f"{_BASE}/users/@me/channels",
            json={"recipient_id": self._user_id},
            headers=self._headers(),
        ) as r:
            data = await r.json()
            self._dm_channel_id = data.get("id", "")
        return self._dm_channel_id

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=2000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"substrate": "discord-dm", "requires": "aiohttp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from(encoded_chunk)
        loc: dict = {"token": token, "manifest_id": manifest_id}
        self._reg[token] = {"chunk": encoded_chunk, "manifest_id": manifest_id}
        if self._token and self._user_id:
            channel_id = await self._get_dm_channel()
            if channel_id:
                sess = await self._sess()
                content = f"PICARD:{token}:{manifest_id}\n{encoded_chunk}"[:2000]
                async with sess.post(
                    f"{_BASE}/channels/{channel_id}/messages",
                    json={"content": content},
                    headers=self._headers(),
                ) as r:
                    data = await r.json()
                    if "id" in data:
                        loc["message_id"] = data["id"]
                        loc["channel_id"] = channel_id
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
        if self._token and "message_id" in loc and "channel_id" in loc:
            sess = await self._sess()
            async with sess.delete(
                f"{_BASE}/channels/{loc['channel_id']}/messages/{loc['message_id']}",
                headers=self._headers(),
            ):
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
            async with sess.get(f"{_BASE}/users/@me", headers=self._headers()) as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
