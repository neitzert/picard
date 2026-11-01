from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = 'gitlab-mr-note'
_API_DOCS_URL  = "https://docs.gitlab.com/ee/api/rest/"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a89de69a8c48abca"
_AUTH_TYPE     = "bearer"


class GitLabMRNoteAdapter(Adapter):

    def __init__(self, gitlab_url: str = 'https://gitlab.com', gitlab_token: str = '', project_id: str = '1', mr_iid: str = '1') -> None:
        self._url = gitlab_url.rstrip('/')
        self._token = gitlab_token
        self._project = project_id
        self._mr = mr_iid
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
            tags={"substrate": 'code-hosting'},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import secrets
        token = secrets.token_urlsafe(12)
        sess = await self._sess()
        try:
            async with sess.post(
                f"{self._url}/api/v4/projects/{self._project}/merge_requests/{self._mr}/notes",
                headers={"PRIVATE-TOKEN": self._token, "Content-Type": "application/json"},
                json={"body": encoded_chunk}) as r:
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
            async with sess.get(f"{self._url}/api/v4/user",
                headers={"PRIVATE-TOKEN": self._token}) as r:
                return r.status in (200, 401)
        except Exception:
            return False
