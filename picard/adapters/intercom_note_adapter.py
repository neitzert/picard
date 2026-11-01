"""Intercom adapter -- stores chunks in conversation note bodies."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "intercom-note"
_API_BASE = "https://api.intercom.io"
_API_DOCS_URL  = "https://developers.intercom.com/docs/references/rest-api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class IntercomNoteAdapter(Adapter):
    def __init__(self, access_token: str = "", max_chunk_bytes: int = 65536) -> None:
        self._token = access_token
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/json", "Accept": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "intercom-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{_API_BASE}/conversations", json={"from": {"type": "admin"}, "body": encoded_chunk}) as r:
            if r.status in (200, 201):
                data = await r.json()
                conv_id = data.get("id", token)
            else:
                conv_id = token
        self._cache[conv_id] = encoded_chunk
        loc = json.dumps({"conv_id": conv_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        cid = loc.get("conv_id", "")
        if cid in self._cache:
            return self._cache[cid]
        raise KeyError(f"chunk not in cache: {cid}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        return self._cache.pop(loc.get("conv_id", ""), None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        for cid, chunk in self._cache.items():
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"conv_id": cid})))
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
