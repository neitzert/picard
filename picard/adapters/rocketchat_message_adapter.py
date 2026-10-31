"""Rocket.Chat adapter -- stores chunks as Rocket.Chat messages."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "rocketchat-message"


def _manifest_from(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class RocketChatMessageAdapter(Adapter):
    """Stores chunks as Rocket.Chat channel messages via REST API."""

    def __init__(
        self,
        *,
        server_url: str = "",
        user_id: str = "",
        auth_token: str = "",
        room_id: str = "",
    ) -> None:
        self._url = server_url.rstrip("/")
        self._user_id = user_id
        self._auth_token = auth_token
        self._room = room_id
        self._reg: dict[str, dict] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def _headers(self) -> dict:
        return {"X-Auth-Token": self._auth_token, "X-User-Id": self._user_id}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=16000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "rocketchat-message", "requires": "aiohttp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from(encoded_chunk)
        loc: dict = {"token": token, "manifest_id": manifest_id}
        self._reg[token] = {"chunk": encoded_chunk, "manifest_id": manifest_id}
        if self._url and self._auth_token and self._room:
            sess = await self._sess()
            msg = f"PICARD:{token}:{manifest_id}\n{encoded_chunk}"
            async with sess.post(
                f"{self._url}/api/v1/chat.sendMessage",
                json={"message": {"rid": self._room, "msg": msg}},
                headers=self._headers(),
            ) as r:
                data = await r.json()
                if data.get("success") and "message" in data:
                    loc["msg_id"] = data["message"]["_id"]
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
        if self._url and self._auth_token and "msg_id" in loc:
            sess = await self._sess()
            async with sess.post(
                f"{self._url}/api/v1/chat.delete",
                json={"roomId": self._room, "msgId": loc["msg_id"]},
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
        if not self._url:
            return False
        try:
            sess = await self._sess()
            async with sess.get(
                f"{self._url}/api/v1/me",
                headers=self._headers(),
            ) as r:
                data = await r.json()
                return data.get("success", False)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
