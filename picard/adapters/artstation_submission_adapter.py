"""ArtStation adapter -- stores chunks in project description fields."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "artstation-submission"
_API_BASE      = "https://www.artstation.com/api/v2"
_API_DOCS_URL  = "https://docs.artstation.com/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class ArtstationSubmissionAdapter(Adapter):
    def __init__(self, api_key: str = "", session_cookie: str = "", max_chunk_bytes: int = 3000) -> None:
        self._api_key = api_key
        self._cookie = session_cookie
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            headers = {}
            if self._api_key:
                headers["X-Api-Key"] = self._api_key
            if self._cookie:
                headers["Cookie"] = self._cookie
            self._session = aiohttp.ClientSession(headers=headers)
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "artstation-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{_API_BASE}/projects.json", json={"project": {"title": f"picard-{token}", "description": encoded_chunk, "hide_as_adult": False, "visible_on_artstation": False}}) as r:
            r.raise_for_status()
            data = await r.json()
            project_id = data.get("id", token)
        self._cache[str(project_id)] = encoded_chunk
        loc = json.dumps({"project_id": project_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        pid = str(loc.get("project_id", ""))
        if pid in self._cache:
            return self._cache[pid]
        s = await self._sess()
        async with s.get(f"{_API_BASE}/projects/{pid}.json") as r:
            r.raise_for_status()
            data = await r.json()
        return data.get("description", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        pid = str(loc.get("project_id", ""))
        self._cache.pop(pid, None)
        s = await self._sess()
        async with s.delete(f"{_API_BASE}/projects/{pid}.json") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        for pid, chunk in self._cache.items():
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"project_id": pid})))
        return refs

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{_API_BASE}/current_member.json") as r:
                return r.status in (200, 401)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
