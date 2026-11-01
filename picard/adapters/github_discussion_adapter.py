from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "github-discussion"
_TOKEN_ENV     = "GITHUB_TOKEN"
_API_BASE      = "https://api.github.com/graphql"
_API_DOCS_URL  = "https://docs.github.com/en/rest"
_API_VERSION   = "graphql"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class GitHubDiscussionAdapter(Adapter):

    def __init__(
        self,
        token: str = "",
        repo_owner: str = "",
        repo_name: str = "",
        category_id: str = "",
    ) -> None:
        self._token = token
        self._owner = repo_owner
        self._repo = repo_name
        self._category = category_id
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
            rate_limit_per_min=83,
            tags={"substrate": "community"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        sess = await self._sess()
        repo_q = "query GetRepo($owner: String!, $name: String!) { repository(owner: $owner, name: $name) { id } }"
        _gh_headers = {
            "Authorization": f"Bearer {self._token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
        }
        async with sess.post(_API_BASE, headers=_gh_headers, json={"query": repo_q, "variables": {"owner": self._owner, "name": self._repo}}) as r:
            r.raise_for_status()
            repo_data = await r.json()
            repo_id = repo_data.get("data", {}).get("repository", {}).get("id", "")
        mutation = ("mutation CreateDiscussion($repoId: ID!, $categoryId: ID!, $body: String!, $title: String!)"
            "{ createDiscussion(input: {repositoryId: $repoId, categoryId: $categoryId, body: $body, title: $title})"
            "{ discussion { id } } }")
        async with sess.post(_API_BASE, headers=_gh_headers, json={"query": mutation, "variables": {"repoId": repo_id, "categoryId": self._category, "body": encoded_chunk, "title": "pchk"}}) as resp:
            resp.raise_for_status()
            data = await resp.json()
            disc_id = data.get("data", {}).get("createDiscussion", {}).get("discussion", {}).get("id", "")
        loc = json.dumps({"id": disc_id})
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
            async with sess.get("https://api.github.com/user", headers={"Authorization": f"Bearer {self._token}", "X-GitHub-Api-Version": "2022-11-28", "Accept": "application/vnd.github+json"}) as r:
                return r.status == 200
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
