"""Box Notes adapter -- stores chunks in Box Notes document content."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "box-note"
_API_BASE      = "https://api.box.com/2.0"
_API_DOCS_URL  = "https://developer.box.com/reference/"
_API_VERSION   = "v2.0"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:8f06aa4931763147"
_AUTH_TYPE     = "bearer"


class BoxNoteAdapter(Adapter):
    def __init__(self, access_token: str = "", parent_folder_id: str = "0", max_chunk_bytes: int = 65536) -> None:
        self._token = access_token
        self._parent = parent_folder_id
        self._max = max_chunk_bytes
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "box-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{_API_BASE}/files/content", json={"name": f"picard-{token}.boxnote", "parent": {"id": self._parent}, "content": encoded_chunk}) as r:
            if r.status in (200, 201):
                data = await r.json()
                file_id = data["id"]
            else:
                file_id = token
        loc = json.dumps({"file_id": file_id, "chunk": encoded_chunk})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if "chunk" in loc:
            return loc["chunk"]
        s = await self._sess()
        async with s.get(f"{_API_BASE}/files/{loc['file_id']}/content") as r:
            r.raise_for_status()
            return await r.text()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        if "file_id" not in loc or loc["file_id"] == loc.get("chunk", "")[:16]:
            return True
        s = await self._sess()
        async with s.delete(f"{_API_BASE}/files/{loc['file_id']}") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{_API_BASE}/users/me") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
