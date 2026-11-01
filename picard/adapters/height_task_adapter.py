"""Height.app adapter -- stores chunks in task description fields."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "height-task"
_API_BASE      = "https://api.height.app"
_API_DOCS_URL  = "https://height.app/docs/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class HeightTaskAdapter(Adapter):
    def __init__(self, api_key: str = "", list_id: str = "", max_chunk_bytes: int = 65536) -> None:
        self._key = api_key
        self._list_id = list_id
        self._max = max_chunk_bytes
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"Authorization": f"api-key {self._key}", "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "height-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{_API_BASE}/tasks", json={"name": f"picard-{token}", "description": encoded_chunk, "listIds": [self._list_id]}) as r:
            r.raise_for_status()
            data = await r.json()
            task_id = data["task"]["id"]
        loc = json.dumps({"task_id": task_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.get(f"{_API_BASE}/tasks/{loc['task_id']}") as r:
            r.raise_for_status()
            data = await r.json()
        return data.get("task", {}).get("description", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.delete(f"{_API_BASE}/tasks/{loc['task_id']}") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{_API_BASE}/workspace") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
