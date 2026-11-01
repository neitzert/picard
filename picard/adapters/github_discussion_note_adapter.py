"""
github-discussion-note adapter -- stores chunks via GitHub Discussions GraphQL API.

GitHub Discussions is GraphQL-only (no REST endpoint).
"""
from __future__ import annotations
import aiohttp, json, os
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "github-discussion-note"
_BASE          = "https://api.github.com/graphql"
_TOKEN_ENV     = "GITHUB_TOKEN"
_API_DOCS_URL  = "https://docs.github.com/en/rest"
_API_VERSION   = "graphql"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


@register_adapter
class GithubDiscussionNoteAdapter(Adapter):
    """Stores PICARD chunks as GitHub Discussions via GraphQL."""

    def __init__(
        self,
        api_token: str = "",
        repo_id: str = "",
        category_id: str = "",
    ) -> None:
        self._token = api_token or os.getenv(_TOKEN_ENV, "")
        self._repo_id = repo_id or os.getenv("GITHUB_REPO_ID", "")
        self._category_id = category_id or os.getenv("GITHUB_DISCUSSION_CATEGORY_ID", "")
        self._cache: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True,
            ordered=False, rate_limit_per_min=83,
            tags={"substrate": "saas", "category": "vcs"},
        )

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
        }

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._token:
            raise RuntimeError(f"{_TOKEN_ENV} not set")
        mutation = (
            "mutation CreateDiscussion($repoId: ID!, $categoryId: ID!, $body: String!, $title: String!) "
            "{ createDiscussion(input: {repositoryId: $repoId, categoryId: $categoryId, body: $body, title: $title}) "
            "{ discussion { id } } }"
        )
        async with aiohttp.ClientSession() as s:
            async with s.post(
                _BASE,
                headers=self._headers(),
                json={
                    "query": mutation,
                    "variables": {
                        "repoId": self._repo_id,
                        "categoryId": self._category_id,
                        "body": encoded_chunk,
                        "title": "picard-chunk",
                    },
                },
            ) as r:
                r.raise_for_status()
                data = await r.json()
        disc_id = (
            data.get("data", {})
            .get("createDiscussion", {})
            .get("discussion", {})
            .get("id", "")
        )
        loc = json.dumps({"id": disc_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"chunk not in cache: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return self._cache.pop(ref.location, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=loc)
            for loc, body in self._cache.items()
            if manifest_id in body
        ]

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(
                    "https://api.github.com/user",
                    headers=self._headers(),
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as r:
                    return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        pass
