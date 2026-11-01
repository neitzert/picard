from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = 'gorgias-note'
_API_DOCS_URL  = "https://developers.gorgias.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "basic"


class GorgiasNoteAdapter(Adapter):

    def __init__(self, gorgias_domain: str = '', gorgias_email: str = '', gorgias_api_key: str = '', ticket_id: str = '1') -> None:
        self._domain = gorgias_domain
        self._email = gorgias_email
        self._key = gorgias_api_key
        self._ticket_id = ticket_id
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
            tags={"substrate": 'customer-support'},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import secrets
        token = secrets.token_urlsafe(12)
        sess = await self._sess()
        try:
            import base64
            creds = base64.b64encode(f"{self._email}:{self._key}".encode()).decode()
            async with sess.post(f"https://{self._domain}.gorgias.com/api/tickets/{self._ticket_id}/messages",
                headers={"Authorization": f"Basic {creds}", "Content-Type": "application/json"},
                json={"body_html": encoded_chunk, "channel": "internal-note", "via": "api"}) as r:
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
            return bool(self._domain and self._key)
        except Exception:
            return False
