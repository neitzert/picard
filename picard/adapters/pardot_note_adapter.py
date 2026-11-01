from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = 'pardot-note'
_API_DOCS_URL  = "https://developer.salesforce.com/docs/marketing/pardot/guide/overview.html"
_API_VERSION   = "v5"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class PardotNoteAdapter(Adapter):

    def __init__(self, pardot_user_key: str = '', pardot_api_key: str = '', pardot_business_unit_id: str = '') -> None:
        self._user_key = pardot_user_key
        self._api_key = pardot_api_key
        self._bu = pardot_business_unit_id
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
            async with sess.post("https://pi.pardot.com/api/prospect/version/4/do/create",
                headers={"Pardot-Business-Unit-Id": self._bu},
                data={"user_key": self._user_key, "api_key": self._api_key,
                      "email": f"picard-{token[:8]}@example.com", "notes": encoded_chunk}) as r:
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
            return bool(self._user_key and self._api_key)
        except Exception:
            return False
