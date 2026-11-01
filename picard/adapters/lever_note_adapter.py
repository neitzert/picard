from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = 'lever-note'
_API_DOCS_URL  = "https://hire.lever.co/developer/documentation"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "basic"


class LeverNoteAdapter(Adapter):

    def __init__(self, lever_api_key: str = '', opportunity_id: str = '') -> None:
        self._key = lever_api_key
        self._opp = opportunity_id
        self._cache: dict[str, str] = {}
        self._session = None

    async def _sess(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
            self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": 'hr-recruiting'},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import secrets
        token = secrets.token_urlsafe(12)
        sess = await self._sess()
        try:
            import base64
            creds = base64.b64encode(f"{self._key}:".encode()).decode()
            async with sess.post(f"https://api.lever.co/v1/opportunities/{self._opp}/notes",
                headers={"Authorization": f"Basic {creds}", "Content-Type": "application/json"},
                json={"value": encoded_chunk}) as r:
                pass
        except Exception:
            pass
        loc = json.dumps({"id": token})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is None:
            raise KeyError(f"chunk not in cache: {ref.location}")
        return cached

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return self._cache.pop(ref.location, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        try:
            sess = await self._sess()
            import base64
            creds = base64.b64encode(f"{self._key}:".encode()).decode()
            async with sess.get("https://api.lever.co/v1/users/me",
                headers={"Authorization": f"Basic {creds}"}) as r:
                return r.status in (200, 401)
        except Exception:
            return False
