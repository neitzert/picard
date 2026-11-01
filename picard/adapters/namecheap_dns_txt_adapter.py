from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'namecheap-dns-txt'
_API_BASE      = 'https://api.namecheap.com/xml.response'
_API_DOCS_URL  = "https://www.namecheap.com/support/api/intro/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class NamecheapDnsTxtAdapter(Adapter):

    def __init__(
        self,
        api_user: str = "",
        api_key: str = "",
        client_ip: str = "127.0.0.1",
        sld: str = "",
        tld: str = "com",
        host: str = "_picard",
    ) -> None:
        self._user = api_user
        self._key = api_key
        self._ip = client_ip
        self._sld = sld
        self._tld = tld
        self._host = host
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
        params = {"ApiUser": self._user, "ApiKey": self._key, "UserName": self._user, "ClientIp": self._ip, "Command": "namecheap.domains.dns.setHosts", "SLD": self._sld, "TLD": self._tld, "HostName1": self._host, "RecordType1": "TXT", "Address1": encoded_chunk[:255], "TTL1": "60"}
        async with sess.get(_API_BASE, params=params) as resp:
            resp.raise_for_status()
        rec_id = uuid.uuid4().hex
        loc = json.dumps({"id": rec_id, "host": self._host})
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
            params = {"ApiUser": self._user, "ApiKey": self._key, "UserName": self._user, "ClientIp": self._ip, "Command": "namecheap.users.getBalances"}
            async with sess.get(_API_BASE, params=params) as r:
                return r.status == 200
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
