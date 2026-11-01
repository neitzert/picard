"""Dribbble adapter -- stores chunks in shot description fields."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "dribbble-shot"
_API_BASE      = "https://api.dribbble.com/v2"
_API_DOCS_URL  = "https://developer.dribbble.com/v2/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:ef55eccf633c6160"
_AUTH_TYPE     = "bearer"


class DribbbleShotAdapter(Adapter):
    def __init__(self, access_token: str = "", max_chunk_bytes: int = 1200) -> None:
        self._token = access_token
        self._max = max_chunk_bytes
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"Authorization": f"Bearer {self._token}"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "dribbble-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{_API_BASE}/shots", json={"title": f"picard-{token}", "description": encoded_chunk, "tags": ["picard"]}) as r:
            r.raise_for_status()
            data = await r.json()
            shot_id = data["id"]
        loc = json.dumps({"shot_id": shot_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.get(f"{_API_BASE}/shots/{loc['shot_id']}") as r:
            r.raise_for_status()
            data = await r.json()
        return data.get("description", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.delete(f"{_API_BASE}/shots/{loc['shot_id']}") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        s = await self._sess()
        refs: list[StoredChunkRef] = []
        async with s.get(f"{_API_BASE}/user/shots?per_page=100") as r:
            if r.status != 200:
                return refs
            shots = await r.json()
        for shot in shots:
            if manifest_id in (shot.get("description") or ""):
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"shot_id": shot["id"]})))
        return refs

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{_API_BASE}/user") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
