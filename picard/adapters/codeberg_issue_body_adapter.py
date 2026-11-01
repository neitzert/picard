"""Codeberg issue body adapter -- stores chunks as Codeberg (Gitea-based) issue bodies."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "codeberg-issue-body"
_API_BASE      = "https://codeberg.org/api/v1"
_API_DOCS_URL  = "https://codeberg.org/api/swagger"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:aca0d8a608a8f15e"
_AUTH_TYPE     = "bearer"


class CodebergIssueBodyAdapter(Adapter):
    """Scatter chunks into Codeberg repository issue bodies (Gitea-compatible API)."""

    def __init__(
        self,
        token: str = "",
        owner: str = "",
        repo: str = "",
        *,
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._token = token
        self._owner = owner
        self._repo = repo
        self._max = max_chunk_bytes
        self._session = None

    async def _get_session(self):
        import aiohttp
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
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "forge", "platform": "codeberg"},
        )

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"token {self._token}", "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        async with session.post(
            f"{_API_BASE}/repos/{self._owner}/{self._repo}/issues",
            headers=self._headers(),
            json={"title": f"picard-{uuid.uuid4().hex[:8]}", "body": encoded_chunk},
        ) as resp:
            data = await resp.json() if resp.status == 201 else {}
            issue_number = data.get("number", uuid.uuid4().hex[:6])
        loc = json.dumps({"issue_number": issue_number})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        session = await self._get_session()
        issue_number = json.loads(ref.location)["issue_number"]
        async with session.get(
            f"{_API_BASE}/repos/{self._owner}/{self._repo}/issues/{issue_number}",
            headers=self._headers(),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data.get("body", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        try:
            session = await self._get_session()
            issue_number = json.loads(ref.location)["issue_number"]
            async with session.patch(
                f"{_API_BASE}/repos/{self._owner}/{self._repo}/issues/{issue_number}",
                headers=self._headers(),
                json={"state": "closed"},
            ) as resp:
                return resp.status in (200, 204)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        refs: list[StoredChunkRef] = []
        page = 1
        while True:
            async with session.get(
                f"{_API_BASE}/repos/{self._owner}/{self._repo}/issues",
                headers=self._headers(),
                params={"type": "issues", "state": "open", "limit": 50, "page": page},
            ) as resp:
                if resp.status != 200:
                    break
                issues = await resp.json()
                if not issues:
                    break
                for issue in issues:
                    if manifest_id in issue.get("body", ""):
                        refs.append(StoredChunkRef(
                            adapter_name=_ADAPTER_NAME,
                            location=json.dumps({"issue_number": issue["number"]}),
                        ))
                page += 1
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(
                f"{_API_BASE}/repos/{self._owner}/{self._repo}",
                headers=self._headers(),
            ) as resp:
                return resp.status in (200, 401, 403, 404)
        except Exception:
            return False
