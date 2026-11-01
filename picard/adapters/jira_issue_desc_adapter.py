from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'jira-issue-desc'
_API_BASE = 'https://your-domain.atlassian.net'


_API_DOCS_URL  = "https://developer.atlassian.com/cloud/jira/platform/rest/v3/intro/"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"

class JiraIssueDescAdapter(Adapter):

    def __init__(
        self,
        base_url: str = "",
        email: str = "",
        api_token: str = "",
    ) -> None:
        self._base = base_url.rstrip('/')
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
            tags={"substrate": "project-management"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import base64
        sess = await self._sess()
        creds = base64.b64encode(f"{self._email}:{self._token}".encode()).decode()
        async with sess.post(
            f"{self._base}/rest/api/3/issue",
            headers={"Authorization": f"Basic {creds}", "Content-Type": "application/json"},
            json={"fields": {"project": {"key": "PICARD"}, "summary": "pchk", "description": {"type": "doc", "version": 1, "content": [{"type": "paragraph", "content": [{"type": "text", "text": encoded_chunk}]}]}, "issuetype": {"name": "Task"}}},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            issue_id = data.get("id", data.get("key", ""))
        loc = json.dumps({"id": issue_id})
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
            async with sess.get(f"{self._base}/rest/api/3/myself", headers={"Authorization": f"Basic {creds}"}) as r:
                return r.status == 200
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
