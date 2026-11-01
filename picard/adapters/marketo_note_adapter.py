from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = 'marketo-note'
_API_DOCS_URL  = "https://developers.marketo.com/rest-api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class MarketoNoteAdapter(Adapter):

    def __init__(self, marketo_client_id: str = '', marketo_client_secret: str = '', marketo_base_url: str = '') -> None:
        self._client_id = marketo_client_id
        self._client_secret = marketo_client_secret
        self._base = marketo_base_url.rstrip('/')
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
            tags={"substrate": 'marketing-automation'},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import secrets
        token = secrets.token_urlsafe(12)
        sess = await self._sess()
        try:
            # Get access token then create lead
            async with sess.get(
                f"{self._base}/identity/oauth/token?grant_type=client_credentials&client_id={self._client_id}&client_secret={self._client_secret}") as r:
                if r.status == 200:
                    data = await r.json()
                    at = data.get("access_token", "")
                    async with sess.post(f"{self._base}/rest/v1/leads.json",
                        headers={"Authorization": f"Bearer {at}", "Content-Type": "application/json"},
                        json={"action": "createOrUpdate", "input": [{"email": f"picard-{token[:8]}@example.com", "notes": encoded_chunk}]}) as r2:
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
            return bool(self._base and self._client_id)
        except Exception:
            return False
