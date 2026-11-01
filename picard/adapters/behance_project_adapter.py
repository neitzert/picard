"""Behance adapter -- stores chunks in project description fields."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "behance-project"
_API_BASE = "https://api.behance.net/v2"
_API_DOCS_URL  = "https://www.behance.net/dev/api/endpoints/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class BehanceProjectAdapter(Adapter):
    def __init__(self, api_key: str = "", access_token: str = "", max_chunk_bytes: int = 5000) -> None:
        self._api_key = api_key
        self._token = access_token
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            headers = {"Authorization": f"Bearer {self._token}"} if self._token else {}
            self._session = aiohttp.ClientSession(headers=headers)
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "behance-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        params = {"api_key": self._api_key} if self._api_key else {}
        async with s.post(f"{_API_BASE}/projects", params=params, json={"fields": {"description": encoded_chunk, "name": f"picard-{token}"}}) as r:
            r.raise_for_status()
            data = await r.json()
            project_id = data.get("project", {}).get("id", token)
        self._cache[token] = encoded_chunk
        loc = json.dumps({"project_id": project_id, "token": token})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        t = loc.get("token", "")
        if t in self._cache:
            return self._cache[t]
        s = await self._sess()
        params = {"api_key": self._api_key} if self._api_key else {}
        async with s.get(f"{_API_BASE}/projects/{loc['project_id']}", params=params) as r:
            r.raise_for_status()
            data = await r.json()
        return data.get("project", {}).get("description", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        return self._cache.pop(loc.get("token", ""), None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        for token, chunk in self._cache.items():
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"token": token})))
        return refs

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            params = {"api_key": self._api_key} if self._api_key else {}
            async with s.get(f"{_API_BASE}/users/me", params=params) as r:
                return r.status in (200, 401)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
