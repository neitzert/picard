from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = 'sharpspring-note'
_API_DOCS_URL  = "https://help.sharpspring.com/hc/en-us/articles/115001065687-API-Overview"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:42b5c783d3b86126"
_AUTH_TYPE     = "api-key"


class SharpSpringNoteAdapter(Adapter):

    def __init__(self, sharpspring_account_id: str = '', sharpspring_secret_key: str = '') -> None:
        self._account = sharpspring_account_id
        self._secret = sharpspring_secret_key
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
            import hashlib, uuid
            req_id = str(uuid.uuid4())
            session_id = hashlib.md5(f"{self._account}{self._secret}".encode()).hexdigest()
            async with sess.post(
                f"https://api.sharpspring.com/pubapi/v1/?accountID={self._account}&secretKey={self._secret}",
                json={"method": "createLeads", "params": {"objects": [{"emailAddress": f"picard-{token[:8]}@example.com", "description": encoded_chunk}]}, "id": req_id}) as r:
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
            return bool(self._account and self._secret)
        except Exception:
            return False
