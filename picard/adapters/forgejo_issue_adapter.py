"""Forgejo issue adapter -- stores chunks in issue body (Forgejo REST API)."""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "forgejo-issue"
_API_DOCS_URL  = "https://forgejo.org/docs/latest/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ForgejoIssueAdapter(Adapter):
    """Stores chunks in Forgejo issue body via Forgejo REST API.

    Forgejo uses an identical API shape to Gitea, so this adapter follows
    the same implementation with Forgejo-specific env var names.
    """

    def __init__(self, *, token: str = "", base_url: str = "",
                 owner: str = "", repo: str = "") -> None:
        self._token = token or os.getenv("FORGEJO_TOKEN", "")
        self._base_url = (base_url or os.getenv("FORGEJO_BASE_URL", "")).rstrip("/")
        self._owner = owner or os.getenv("FORGEJO_OWNER", "")
        self._repo = repo or os.getenv("FORGEJO_REPO", "")
        self._session = None
        self._reg: dict[str, str] = {}

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json",
             "Accept": "application/json"}
        if self._token:
            h["Authorization"] = f"token {self._token}"
        return h

    @property
    def _issues_url(self) -> str:
        return f"{self._base_url}/api/v1/repos/{self._owner}/{self._repo}/issues"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp", "substrate": "forgejo"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        payload = {
            "title": f"picard:{token}",
            "body": encoded_chunk,
        }
        async with session.post(self._issues_url, json=payload) as resp:
            resp.raise_for_status()
            data = await resp.json()
        issue_number = str(data["number"])
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "issue_number": issue_number,
                                 "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        session = await self._get_session()
        async with session.get(
                f"{self._issues_url}/{loc['issue_number']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("body", "")
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            payload = {"state": "closed"}
            async with session.patch(
                    f"{self._issues_url}/{loc['issue_number']}",
                    json=payload) as resp:
                return resp.status in (200, 201, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        refs: list[StoredChunkRef] = []
        page = 1
        while True:
            async with session.get(
                    self._issues_url,
                    params={"state": "open", "limit": 50, "page": page}) as resp:
                resp.raise_for_status()
                items = await resp.json()
            if not items:
                break
            for item in items:
                title = item.get("title", "")
                if not title.startswith("picard:"):
                    continue
                token = title[len("picard:"):]
                issue_number = str(item["number"])
                chunk = self._reg.get(token, item.get("body", ""))
                if _manifest_id_from_chunk(chunk) == manifest_id:
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"token": token,
                                             "issue_number": issue_number,
                                             "manifest": manifest_id}),
                    ))
            if len(items) < 50:
                break
            page += 1
        return refs

    async def health_check(self) -> bool:
        if not (self._token and self._base_url):
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/api/v1/user") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
