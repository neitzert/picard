"""Zulip adapter -- stores chunks as Zulip stream messages."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "zulip-message"


def _manifest_from(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ZulipMessageAdapter(Adapter):
    """Stores chunks as Zulip stream messages, one topic per manifest."""

    def __init__(
        self,
        *,
        site: str = "",
        email: str = "",
        api_key: str = "",
        stream: str = "picard",
        topic: str = "",
    ) -> None:
        self._site = site.rstrip("/")
        self._email = email
        self._api_key = api_key
        self._stream = stream
        self._topic_base = topic or "picard-chunks"
        self._reg: dict[str, dict] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def _auth(self):
        import aiohttp
        return aiohttp.BasicAuth(self._email, self._api_key)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=10000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"substrate": "zulip-message", "requires": "aiohttp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from(encoded_chunk)
        loc: dict = {"token": token, "manifest_id": manifest_id}
        self._reg[token] = {"chunk": encoded_chunk, "manifest_id": manifest_id}
        if self._site and self._email and self._api_key:
            sess = await self._sess()
            content = f"PICARD:{token}:{manifest_id}\n{encoded_chunk}"
            async with sess.post(
                f"{self._site}/api/v1/messages",
                data={
                    "type": "stream",
                    "to": self._stream,
                    "topic": f"picard-{manifest_id}",
                    "content": content,
                },
                auth=self._auth(),
            ) as r:
                data = await r.json()
                if data.get("result") == "success":
                    loc["message_id"] = data["id"]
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
        if self._site and self._email and self._api_key and "message_id" in loc:
            sess = await self._sess()
            async with sess.delete(
                f"{self._site}/api/v1/messages/{loc['message_id']}",
                auth=self._auth(),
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
        if not self._site or not self._email:
            return False
        try:
            sess = await self._sess()
            async with sess.get(
                f"{self._site}/api/v1/profile",
                auth=self._auth(),
            ) as r:
                data = await r.json()
                return data.get("result") == "success"
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
