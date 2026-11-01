"""Misskey adapter -- stores chunks in note text fields."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "misskey-note"
_API_DOCS_URL  = "https://misskey-hub.net/docs/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class MisskeyNoteAdapter(Adapter):
    def __init__(self, access_token: str = "", base_url: str = "https://misskey.io", max_chunk_bytes: int = 3000) -> None:
        self._token = access_token
        self._base = base_url.rstrip("/")
        self._max = max_chunk_bytes
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "misskey-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        s = await self._sess()
        async with s.post(f"{self._base}/api/notes/create", json={"i": self._token, "text": encoded_chunk, "visibility": "specified"}) as r:
            r.raise_for_status()
            data = await r.json()
            note_id = data["createdNote"]["id"]
        loc = json.dumps({"note_id": note_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.post(f"{self._base}/api/notes/show", json={"i": self._token, "noteId": loc["note_id"]}) as r:
            r.raise_for_status()
            data = await r.json()
        return data.get("text", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.post(f"{self._base}/api/notes/delete", json={"i": self._token, "noteId": loc["note_id"]}) as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        s = await self._sess()
        refs: list[StoredChunkRef] = []
        async with s.post(f"{self._base}/api/notes/search", json={"i": self._token, "query": manifest_id, "limit": 100}) as r:
            if r.status != 200:
                return refs
            notes = await r.json()
        for note in notes:
            if manifest_id in (note.get("text") or ""):
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"note_id": note["id"]})))
        return refs

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.post(f"{self._base}/api/i", json={"i": self._token}) as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
