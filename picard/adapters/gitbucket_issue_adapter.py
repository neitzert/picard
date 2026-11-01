"""gitbucket-issue adapter -- stores chunks in GitBucket issue bodies.

Requires: aiohttp
Credentials: GITBUCKET_TOKEN, GITBUCKET_BASE_URL, GITBUCKET_OWNER, GITBUCKET_REPO
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "gitbucket-issue"
_API_DOCS_URL  = "https://github.com/gitbucket/gitbucket/wiki/API-compatibility"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:68f81f79c9bc387a"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class GitBucketIssueAdapter(Adapter):
    """Store chunks in GitBucket issue bodies via GitHub-compatible REST API."""

    def __init__(
        self,
        *,
        token: str = "",
        base_url: str = "",
        owner: str = "",
        repo: str = "",
    ) -> None:
        self._token = token or os.getenv("GITBUCKET_TOKEN", "")
        self._base = (base_url or os.getenv("GITBUCKET_BASE_URL", "")).rstrip("/")
        self._owner = owner or os.getenv("GITBUCKET_OWNER", "")
        self._repo = repo or os.getenv("GITBUCKET_REPO", "")

    def _headers(self) -> dict:
        return {
            "Authorization": f"token {self._token}",
            "Content-Type": "application/json",
        }

    def _issues_url(self) -> str:
        return f"{self._base}/api/v3/repos/{self._owner}/{self._repo}/issues"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=64 * 1024,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "gitbucket", "type": "devtool"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp

        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        title = (
            f"picard:{manifest_id}:{uuid.uuid4().hex[:8]}"
            if manifest_id
            else f"picard:{uuid.uuid4().hex[:8]}"
        )
        body = f"picard_chunk:{encoded_chunk}"
        async with aiohttp.ClientSession() as session:
            async with session.post(
                self._issues_url(),
                json={"title": title, "body": body},
                headers=self._headers(),
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()
        issue_number = data["number"]
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"issue_number": issue_number}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp

        issue_number = json.loads(ref.location)["issue_number"]
        url = f"{self._issues_url()}/{issue_number}"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=self._headers()) as resp:
                resp.raise_for_status()
                data = await resp.json()
        body = data.get("body", "")
        if body.startswith("picard_chunk:"):
            return body[len("picard_chunk:"):]
        raise ValueError(f"unexpected issue body for #{issue_number}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp

        issue_number = json.loads(ref.location)["issue_number"]
        url = f"{self._issues_url()}/{issue_number}"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.patch(
                    url, json={"state": "closed"}, headers=self._headers()
                ) as resp:
                    return resp.status in (200, 204)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp

        refs = []
        page = 1
        prefix = f"picard:{manifest_id}:"
        async with aiohttp.ClientSession() as session:
            while True:
                params = {"state": "open", "per_page": 100, "page": page}
                async with session.get(self._issues_url(), params=params, headers=self._headers()) as resp:
                    if resp.status != 200:
                        break
                    issues = await resp.json()
                for issue in issues:
                    if issue.get("title", "").startswith(prefix):
                        refs.append(
                            StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"issue_number": issue["number"]}),
                            )
                        )
                if len(issues) < 100:
                    break
                page += 1
        return refs

    async def health_check(self) -> bool:
        try:
            import aiohttp

            url = f"{self._base}/api/v3/user"
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self._headers()) as resp:
                    return resp.status == 200
        except Exception:
            return False
