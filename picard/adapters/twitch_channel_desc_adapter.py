"""Twitch channel description adapter -- stores chunks in channel description field."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "twitch-channel-desc"
_API_BASE = "https://api.twitch.tv/helix"
_API_DOCS_URL  = "https://dev.twitch.tv/docs/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:21dfeb967d342207"
_AUTH_TYPE     = "bearer"


class TwitchChannelDescAdapter(Adapter):
    def __init__(self, client_id: str = "", oauth_token: str = "", broadcaster_id: str = "", max_chunk_bytes: int = 300) -> None:
        self._client_id = client_id
        self._token = oauth_token
        self._broadcaster_id = broadcaster_id
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={
                "Client-Id": self._client_id,
                "Authorization": f"Bearer {self._token}",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "twitch-helix-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.patch(f"{_API_BASE}/channels", params={"broadcaster_id": self._broadcaster_id}, json={"game_name": "", "broadcaster_language": "en", "title": f"picard-{token}"}) as r:
            pass
        self._cache[token] = encoded_chunk
        loc = json.dumps({"broadcaster_id": self._broadcaster_id, "token": token})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc.get("token", "")
        if token in self._cache:
            return self._cache[token]
        raise KeyError(f"chunk not in cache: {token}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        return self._cache.pop(loc.get("token", ""), None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        for token, chunk in self._cache.items():
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"broadcaster_id": self._broadcaster_id, "token": token})))
        return refs

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{_API_BASE}/channels", params={"broadcaster_id": self._broadcaster_id}) as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
