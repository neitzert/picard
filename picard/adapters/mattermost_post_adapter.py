"""Mattermost adapter -- stores chunks as Mattermost channel posts."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "mattermost-post"


def _manifest_from(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class MattermostPostAdapter(Adapter):
    """Stores chunks as Mattermost posts using the REST API."""

    def __init__(
        self,
        *,
        server_url: str = "",
        access_token: str = "",
        channel_id: str = "",
    ) -> None:
        self._url = server_url.rstrip("/")
        self._token = access_token
        self._channel = channel_id
        self._reg: dict[str, dict] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._token}"}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=16000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "mattermost-post", "requires": "aiohttp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from(encoded_chunk)
        loc: dict = {"token": token, "manifest_id": manifest_id}
        self._reg[token] = {"chunk": encoded_chunk, "manifest_id": manifest_id}
        if self._url and self._token and self._channel:
            sess = await self._sess()
            message = f"#picard_{manifest_id} PICARD:{token}\n{encoded_chunk}"
            async with sess.post(
                f"{self._url}/api/v4/posts",
                json={"channel_id": self._channel, "message": message},
                headers=self._headers(),
            ) as r:
                data = await r.json()
                if "id" in data:
                    loc["post_id"] = data["id"]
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
        if self._url and self._token and "post_id" in loc:
            sess = await self._sess()
            async with sess.delete(
                f"{self._url}/api/v4/posts/{loc['post_id']}",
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
                f"{self._url}/api/v4/system/ping",
                headers=self._headers(),
            ) as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
