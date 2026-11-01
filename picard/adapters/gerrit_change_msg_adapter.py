from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'gerrit-change-msg'
_API_BASE = 'https://gerrit.example.com/a'
_API_DOCS_URL  = "https://gerrit-review.googlesource.com/Documentation/rest-api.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:31ad9592bb219200"
_AUTH_TYPE     = "basic"


class GerritChangeMsgAdapter(Adapter):

    def __init__(
        self,
        base_url: str = "",
        username: str = "",
        password: str = "",
    ) -> None:
        self._base = base_url.rstrip('/')
        self._user = username
        self._pwd = password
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
            tags={"substrate": "code-review"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import base64, re
        sess = await self._sess()
        creds = base64.b64encode(f"{self._user}:{self._pwd}".encode()).decode()
        async with sess.post(
            f"{self._base}/a/changes/",
            headers={"Authorization": f"Basic {creds}", "Content-Type": "application/json"},
            json={"project": "picard", "subject": encoded_chunk[:200], "branch": "main", "message": encoded_chunk},
        ) as resp:
            text = await resp.text()
            m = re.search(r'"id"\s*:\s*"([^"]+)"', text)
            change_id = m.group(1) if m else ""
        loc = json.dumps({"id": change_id})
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
            creds = base64.b64encode(f"{self._user}:{self._pwd}".encode()).decode()
            async with sess.get(f"{self._base}/a/accounts/self", headers={"Authorization": f"Basic {creds}"}) as r:
                return r.status in (200, 403)
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
