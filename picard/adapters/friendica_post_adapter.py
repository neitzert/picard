"""Friendica adapter -- stores chunks in post content."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "friendica-post"
_API_DOCS_URL  = "https://friendi.ca/resources/api-documentation/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class FriendicaPostAdapter(Adapter):
    def __init__(self, access_token: str = "", base_url: str = "https://social.example.org", max_chunk_bytes: int = 3000) -> None:
        self._token = access_token
        self._base = base_url.rstrip("/")
        self._max = max_chunk_bytes
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "friendica-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        s = await self._sess()
        async with s.post(f"{self._base}/api/v1/statuses", json={"status": encoded_chunk, "visibility": "direct"}) as r:
            r.raise_for_status()
            data = await r.json()
            status_id = data["id"]
        loc = json.dumps({"status_id": status_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.get(f"{self._base}/api/v1/statuses/{loc['status_id']}") as r:
            r.raise_for_status()
            data = await r.json()
        return data.get("text", data.get("content", ""))

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.delete(f"{self._base}/api/v1/statuses/{loc['status_id']}") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._base}/api/v1/accounts/verify_credentials") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
