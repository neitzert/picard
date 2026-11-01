"""
github-deployment-note adapter -- stores chunks as GitHub deployment descriptions.

Deployments cannot be deleted via the API; inactive status is set instead.
Each chunk is stored in the description field of a new deployment.
"""
from __future__ import annotations
import aiohttp, json, os
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "github-deployment-note"
_BASE          = "https://api.github.com"
_TOKEN_ENV     = "GITHUB_TOKEN"
_API_DOCS_URL  = "https://docs.github.com/en/rest"
_API_VERSION   = "2022-11-28"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


@register_adapter
class GithubDeploymentNoteAdapter(Adapter):
    """Stores PICARD chunks as GitHub deployment descriptions."""

    def __init__(
        self,
        api_token: str = "",
        owner: str = "",
        repo: str = "",
    ) -> None:
        self._token = api_token or os.getenv(_TOKEN_ENV, "")
        self._owner = owner or os.getenv("GITHUB_OWNER", "")
        self._repo = repo or os.getenv("GITHUB_REPO", "")

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True,
            ordered=False, rate_limit_per_min=83,
            tags={"substrate": "saas", "category": "vcs"},
        )

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "X-GitHub-Api-Version": _API_VERSION,
            "Accept": "application/vnd.github+json",
        }

    def _deployments_url(self) -> str:
        return f"{_BASE}/repos/{self._owner}/{self._repo}/deployments"

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._token:
            raise RuntimeError(f"{_TOKEN_ENV} not set")
        async with aiohttp.ClientSession() as s:
            async with s.post(
                self._deployments_url(),
                headers=self._headers(),
                json={
                    "ref": "main",
                    "description": encoded_chunk,
                    "environment": "picard",
                    "auto_merge": False,
                    "required_contexts": [],
                },
            ) as r:
                r.raise_for_status()
                data = await r.json()
        deployment_id = data["id"]
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": deployment_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as s:
            async with s.get(
                f"{self._deployments_url()}/{loc['id']}",
                headers=self._headers(),
            ) as r:
                r.raise_for_status()
                data = await r.json()
        return data["description"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        """GitHub does not support deleting deployments; mark inactive instead."""
        loc = json.loads(ref.location)
        try:
            async with aiohttp.ClientSession() as s:
                async with s.post(
                    f"{self._deployments_url()}/{loc['id']}/statuses",
                    headers=self._headers(),
                    json={"state": "inactive"},
                ) as r:
                    return r.status in (201, 200)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(
                    self._deployments_url(),
                    headers=self._headers(),
                    params={"environment": "picard", "per_page": 100},
                ) as r:
                    if r.status >= 400:
                        return []
                    items = await r.json()
            for item in items:
                desc = item.get("description", "")
                if manifest_id in desc:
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
        pass
