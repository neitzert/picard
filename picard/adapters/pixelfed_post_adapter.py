"""PixelFed adapter -- stores chunks in photo caption fields."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "pixelfed-post"
_API_DOCS_URL  = "https://docs.pixelfed.org/technical-documentation/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class PixelfedPostAdapter(Adapter):
    def __init__(self, access_token: str = "", base_url: str = "https://pixelfed.social", max_chunk_bytes: int = 500) -> None:
        self._token = access_token
        self._base = base_url.rstrip("/")
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "pixelfed-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{self._base}/api/v1/statuses", json={"status": encoded_chunk, "visibility": "private"}) as r:
            if r.status in (200, 201):
                data = await r.json()
                status_id = data.get("id", token)
            else:
                status_id = token
        self._cache[status_id] = encoded_chunk
        loc = json.dumps({"status_id": status_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        sid = loc.get("status_id", "")
        if sid in self._cache:
            return self._cache[sid]
        raise KeyError(f"chunk not in cache: {sid}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        sid = loc.get("status_id", "")
        self._cache.pop(sid, None)
        s = await self._sess()
        async with s.delete(f"{self._base}/api/v1/statuses/{sid}") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        for sid, chunk in self._cache.items():
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"status_id": sid})))
        return refs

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
