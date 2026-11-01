"""
github-actions-output adapter -- stores chunks as commit comments via the GitHub REST API.
"""
from __future__ import annotations
import aiohttp, json, os
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "github-actions-output"
_BASE          = "https://api.github.com"
_TOKEN_ENV     = "GITHUB_TOKEN"
_API_DOCS_URL  = "https://docs.github.com/en/rest"
_API_VERSION   = "2022-11-28"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class GithubActionsOutputAdapter(Adapter):
    """Stores PICARD chunks as commit comments on GitHub."""

    def __init__(
        self,
        api_token: str = "",
        owner: str = "",
        repo: str = "",
        commit_sha: str = "HEAD",
    ) -> None:
        self._token = api_token or os.getenv(_TOKEN_ENV, "")
        self._owner = owner or os.getenv("GITHUB_OWNER", "")
        self._repo = repo or os.getenv("GITHUB_REPO", "")
        self._commit_sha = commit_sha
        self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=83,
            tags={"substrate": "github-actions-artifact"},
        )

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "X-GitHub-Api-Version": _API_VERSION,
            "Accept": "application/vnd.github+json",
        }

    async def _get_session(self):
        if self._session is None:
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._token:
            raise RuntimeError(f"{_TOKEN_ENV} not set")
        async with aiohttp.ClientSession() as s:
            async with s.post(
                f"{_BASE}/repos/{self._owner}/{self._repo}/commits/{self._commit_sha}/comments",
                headers=self._headers(),
                json={"body": encoded_chunk},
            ) as r:
                r.raise_for_status()
                data = await r.json()
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": data["id"]}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as s:
            async with s.get(
                f"{_BASE}/repos/{self._owner}/{self._repo}/comments/{loc['id']}",
                headers=self._headers(),
            ) as r:
                r.raise_for_status()
                data = await r.json()
        return data["body"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            async with aiohttp.ClientSession() as s:
                async with s.delete(
                    f"{_BASE}/repos/{self._owner}/{self._repo}/comments/{loc['id']}",
                    headers=self._headers(),
                ) as r:
                    return r.status == 204
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(
                    f"{_BASE}/repos/{self._owner}/{self._repo}/commits/{self._commit_sha}/comments",
                    headers=self._headers(),
                    params={"per_page": 100},
                ) as r:
                    if r.status >= 400:
                        return []
                    items = await r.json()
            for item in items:
                body = item.get("body", "")
                if manifest_id in body:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": item["id"]})))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(
                    f"{_BASE}/user",
                    headers=self._headers(),
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as r:
                    return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
