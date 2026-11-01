"""Dailymotion adapter -- stores chunks in video description fields."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "dailymotion-description"
_API_BASE = "https://api.dailymotion.com"
_AUTH_URL = "https://api.dailymotion.com/oauth/token"
_API_DOCS_URL  = "https://developers.dailymotion.com/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class DailymotionDescriptionAdapter(Adapter):
    def __init__(self, api_key: str = "", api_secret: str = "", username: str = "", password: str = "", max_chunk_bytes: int = 3000) -> None:
        self._key = api_key
        self._secret = api_secret
        self._username = username
        self._password = password
        self._max = max_chunk_bytes
        self._access_token: str | None = None
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def _auth(self) -> str:
        if self._access_token:
            return self._access_token
        s = await self._sess()
        async with s.post(_AUTH_URL, data={"grant_type": "password", "client_id": self._key, "client_secret": self._secret, "username": self._username, "password": self._password, "scope": "write"}) as r:
            r.raise_for_status()
            data = await r.json()
        self._access_token = data["access_token"]
        return self._access_token

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "dailymotion-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = await self._auth()
        s = await self._sess()
        async with s.post(f"{_API_BASE}/me/videos", data={"description": encoded_chunk, "title": "picard-chunk", "channel": "tech"}, headers={"Authorization": f"Bearer {token}"}) as r:
            r.raise_for_status()
            data = await r.json()
            video_id = data["id"]
        loc = json.dumps({"video_id": video_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = await self._auth()
        s = await self._sess()
        async with s.get(f"{_API_BASE}/video/{loc['video_id']}?fields=description", headers={"Authorization": f"Bearer {token}"}) as r:
            r.raise_for_status()
            data = await r.json()
        return data["description"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = await self._auth()
        s = await self._sess()
        async with s.delete(f"{_API_BASE}/video/{loc['video_id']}", headers={"Authorization": f"Bearer {token}"}) as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        token = await self._auth()
        s = await self._sess()
        refs: list[StoredChunkRef] = []
        async with s.get(f"{_API_BASE}/me/videos?fields=id,description&limit=100", headers={"Authorization": f"Bearer {token}"}) as r:
            if r.status != 200:
                return refs
            data = await r.json()
        for v in data.get("list", []):
            if manifest_id in (v.get("description") or ""):
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"video_id": v["id"]})))
        return refs

    async def health_check(self) -> bool:
        try:
            await self._auth()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
