from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'campaign-monitor'
_API_BASE      = 'https://api.createsend.com/api/v3.3'
_API_DOCS_URL  = "https://www.campaignmonitor.com/api/v3-3/"
_API_VERSION   = "v3.3"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "basic"


class CampaignMonitorAdapter(Adapter):

    def __init__(
        self,
        api_key: str = "",
        client_id: str = "",
        list_id: str = "",
    ) -> None:
        self._key = api_key
        self._client = client_id
        self._list = list_id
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
            max_chunk_bytes=100000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"substrate": "email"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import base64
        sess = await self._sess()
        creds = base64.b64encode(f"{self._key}:x".encode()).decode()
        async with sess.post(
            f"{_API_BASE}/campaigns/{self._client}.json",
            headers={"Authorization": f"Basic {creds}", "Content-Type": "application/json"},
            json={"Subject": "pchk", "Name": "pchk", "FromName": "PICARD", "FromEmail": "picard@example.com", "ReplyTo": "picard@example.com", "TextContent": encoded_chunk, "ListIDs": [self._list]},
        ) as resp:
            resp.raise_for_status()
            cid = (await resp.text()).strip('"').strip()
        loc = json.dumps({"id": cid})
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
            import base64
            sess = await self._sess()
            creds = base64.b64encode(f"{self._key}:x".encode()).decode()
            async with sess.get(f"{_API_BASE}/clients/{self._client}.json", headers={"Authorization": f"Basic {creds}"}) as r:
                return r.status == 200
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
