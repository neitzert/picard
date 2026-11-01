"""diaspora* adapter -- stores chunks in post content (in-process cache)."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "diaspora-post"
_API_DOCS_URL  = "https://diaspora.github.io/diaspora_federation/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:6c0e6966beded3bf"
_AUTH_TYPE     = "none"


class DiasporaPostAdapter(Adapter):
    def __init__(self, access_token: str = "", base_url: str = "https://joindiaspora.com", max_chunk_bytes: int = 65536) -> None:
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
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=False, ordered=False, tags={"substrate": "diaspora-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{self._base}/api/v1/posts", json={"body": encoded_chunk, "public": False, "aspects": "private"}) as r:
            if r.status in (200, 201):
                data = await r.json()
                post_id = data.get("guid", token)
            else:
                post_id = token
        self._cache[post_id] = encoded_chunk
        loc = json.dumps({"post_id": post_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        pid = loc.get("post_id", "")
        if pid in self._cache:
            return self._cache[pid]
        raise KeyError(f"chunk not in cache: {pid}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        return self._cache.pop(loc.get("post_id", ""), None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        for pid, chunk in self._cache.items():
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"post_id": pid})))
        return refs

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._base}/api/v1/user") as r:
                return r.status in (200, 401)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
