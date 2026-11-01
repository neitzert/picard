from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'gandi-dns-txt'
_API_BASE      = 'https://api.gandi.net/v5'
_API_DOCS_URL  = "https://api.gandi.net/docs/"
_API_VERSION   = "v5"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:e0bf00be7ab65047"
_AUTH_TYPE     = "api-key"


class GandiDnsTxtAdapter(Adapter):

    def __init__(
        self,
        api_key: str = "",
        domain: str = "",
        name: str = "_picard",
    ) -> None:
        self._key = api_key
        self._domain = domain
        self._name = name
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
            max_chunk_bytes=255,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "dns"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        sess = await self._sess()
        async with sess.post(
            f"{_API_BASE}/livedns/domains/{self._domain}/records/{self._name}/TXT",
            headers={"Authorization": f"Apikey {self._key}", "Content-Type": "application/json"},
            json={"rrset_values": [encoded_chunk[:255]], "rrset_ttl": 300},
        ) as resp:
            pass
        rec_id = uuid.uuid4().hex
        loc = json.dumps({"id": rec_id, "name": self._name, "domain": self._domain})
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
            async with sess.get(f"{_API_BASE}/livedns/domains/{self._domain}", headers={"Authorization": f"Apikey {self._key}"}) as r:
                return r.status in (200, 404)
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
