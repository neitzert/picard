from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'cloudflare-dns-txt'
_API_BASE      = 'https://api.cloudflare.com/client/v4'
_API_DOCS_URL  = "https://developers.cloudflare.com/api/"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class CloudflareDnsTxtAdapter(Adapter):

    def __init__(
        self,
        api_token: str = "",
        zone_id: str = "",
        domain: str = "",
    ) -> None:
        self._token = api_token
        self._zone = zone_id
        self._domain = domain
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
        sess = await self._sess()
        async with sess.post(
            f"{_API_BASE}/zones/{self._zone}/dns_records",
            headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"},
            json={"type": "TXT", "name": self._domain, "content": encoded_chunk[:255], "ttl": 60},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            rec_id = data.get("result", {}).get("id", "")
        loc = json.dumps({"id": rec_id, "zone": self._zone})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is None:
            raise KeyError(f"chunk not in cache: {ref.location}")
        return cached

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        try:
            sess = await self._sess()
            doc = json.loads(ref.location)
            async with sess.delete(
                f"{_API_BASE}/zones/{doc['zone']}/dns_records/{doc['id']}",
                headers={"Authorization": f"Bearer {self._token}"},
            ) as resp:
                self._cache.pop(ref.location, None)
                return resp.status in (200, 204, 404)
        except Exception:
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
            async with sess.get(f"{_API_BASE}/user/tokens/verify", headers={"Authorization": f"Bearer {self._token}"}) as r:
                return r.status == 200
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
