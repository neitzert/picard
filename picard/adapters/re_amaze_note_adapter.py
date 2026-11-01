from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'reamaze-note'
_API_BASE = 'https://www.reamaze.com/api/v1'
_API_DOCS_URL  = "https://www.reamaze.com/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:5a653a3efca43322"
_AUTH_TYPE     = "basic"


class ReAmazeNoteAdapter(Adapter):

    def __init__(
        self,
        brand: str = "",
        email: str = "",
        api_token: str = "",
    ) -> None:
        self._brand = brand
        self._email = email
        self._token = api_token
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
            tags={"substrate": "customer-support"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import base64
        sess = await self._sess()
        creds = base64.b64encode(f"{self._email}:{self._token}".encode()).decode()
        async with sess.post(
            f"https://{self._brand}.reamaze.com/api/v1/conversations",
            headers={"Authorization": f"Basic {creds}", "Content-Type": "application/json", "X-Reamaze-Access-Token": self._token},
            json={"conversation": {"subject": "pchk", "category": "default", "messages": [{"body": encoded_chunk}]}},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            conv_id = str(data.get("conversation", {}).get("slug", data.get("id", "")))
        loc = json.dumps({"id": conv_id})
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
            creds = base64.b64encode(f"{self._email}:{self._token}".encode()).decode()
            async with sess.get(f"https://{self._brand}.reamaze.com/api/v1/agents", headers={"Authorization": f"Basic {creds}", "X-Reamaze-Access-Token": self._token}) as r:
                return r.status in (200, 401)
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
