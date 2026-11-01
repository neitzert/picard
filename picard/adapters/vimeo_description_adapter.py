"""Vimeo adapter -- stores chunks in video description fields."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "vimeo-description"
_API_BASE = "https://api.vimeo.com"
_API_DOCS_URL  = "https://developer.vimeo.com/api/reference"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a7a93fd1930a610f"
_AUTH_TYPE     = "none"


class VimeoDescriptionAdapter(Adapter):
    def __init__(self, access_token: str = "", max_chunk_bytes: int = 5000) -> None:
        self._token = access_token
        self._max = max_chunk_bytes
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
                "Accept": "application/vnd.vimeo.*+json;version=3.4",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "vimeo-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        s = await self._sess()
        async with s.post(f"{_API_BASE}/me/videos", json={"upload": {"approach": "post", "size": 0}}) as r:
            r.raise_for_status()
            data = await r.json()
            video_uri = data["uri"]
        async with s.patch(f"{_API_BASE}{video_uri}", json={"name": f"picard-chunk", "description": encoded_chunk}) as r:
            r.raise_for_status()
        loc = json.dumps({"uri": video_uri})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.get(f"{_API_BASE}{loc['uri']}?fields=description") as r:
            r.raise_for_status()
            data = await r.json()
        return data["description"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.delete(f"{_API_BASE}{loc['uri']}") as r:
            return r.status in (204, 200)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        s = await self._sess()
        refs: list[StoredChunkRef] = []
        page = 1
        while True:
            async with s.get(f"{_API_BASE}/me/videos?page={page}&per_page=100&fields=uri,description") as r:
                if r.status != 200:
                    break
                data = await r.json()
            for v in data.get("data", []):
                desc = v.get("description") or ""
                if manifest_id in desc:
                    refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"uri": v["uri"]})))
            if not data.get("paging", {}).get("next"):
                break
            page += 1
        return refs

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{_API_BASE}/me") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
