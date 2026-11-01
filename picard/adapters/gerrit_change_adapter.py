"""gerrit-change adapter -- stores chunks in Gerrit change commit messages.

Requires: aiohttp
Credentials: GERRIT_BASE_URL, GERRIT_USERNAME, GERRIT_PASSWORD
Uses HTTP Basic authentication (Gerrit REST API uses Basic auth for /a/ endpoints).
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "gerrit-change"
_API_DOCS_URL  = "https://gerrit-review.googlesource.com/Documentation/rest-api.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:31ad9592bb219200"
_AUTH_TYPE     = "basic"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class GerritChangeAdapter(Adapter):
    """Store chunks in Gerrit change commit messages via REST API."""

    def __init__(
        self,
        *,
        base_url: str = "",
        username: str = "",
        password: str = "",
    ) -> None:
        self._base = (base_url or os.getenv("GERRIT_BASE_URL", "")).rstrip("/")
        self._username = username or os.getenv("GERRIT_USERNAME", "")
        self._password = password or os.getenv("GERRIT_PASSWORD", "")

    def _auth(self):
        import aiohttp
        return aiohttp.BasicAuth(self._username, self._password)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=64 * 1024,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "gerrit", "type": "devtool"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp

        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        subject = (
            f"picard:{manifest_id}:{uuid.uuid4().hex[:8]}"
            if manifest_id
            else f"picard:{uuid.uuid4().hex[:8]}"
        )
        commit_message = f"{subject}\n\npicard_data:{encoded_chunk}\n"
        body = {
            "project": "picard-storage",
            "subject": subject,
            "branch": "main",
            "new_branch": False,
            "commit_message": commit_message,
        }
        url = f"{self._base}/a/changes/"
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url, json=body, auth=self._auth(),
                headers={"Content-Type": "application/json"},
            ) as resp:
                resp.raise_for_status()
                text = await resp.text()
                text = text.lstrip(")]}'\n")
                data = json.loads(text)
        change_id = data["id"]
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"change_id": change_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp

        change_id = json.loads(ref.location)["change_id"]
        url = f"{self._base}/a/changes/{change_id}/detail"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, auth=self._auth()) as resp:
                resp.raise_for_status()
                text = await resp.text()
        text = text.lstrip(")]}'\n")
        data = json.loads(text)
        revisions = data.get("revisions", {})
        if revisions:
            rev_sha = list(revisions.keys())[0]
            url2 = f"{self._base}/a/changes/{change_id}/revisions/{rev_sha}/commit"
            async with aiohttp.ClientSession() as session:
                async with session.get(url2, auth=self._auth()) as resp2:
                    t2 = await resp2.text()
            t2 = t2.lstrip(")]}'\n")
            commit_data = json.loads(t2)
            message = commit_data.get("message", "")
            for line in message.splitlines():
                if line.startswith("picard_data:"):
                    return line[len("picard_data:"):]
        raise ValueError(f"no picard data in change {change_id}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp

        change_id = json.loads(ref.location)["change_id"]
        url = f"{self._base}/a/changes/{change_id}/abandon"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, auth=self._auth()) as resp:
                    return resp.status in (200, 204)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp

        query = f"message:picard:{manifest_id}"
        url = f"{self._base}/a/changes/"
        params = {"q": query, "n": 500}
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, auth=self._auth()) as resp:
                if resp.status != 200:
                    return []
                text = await resp.text()
        text = text.lstrip(")]}'\n")
        results = json.loads(text)
        return [
            StoredChunkRef(adapter_name=_NAME, location=json.dumps({"change_id": c["id"]}))
            for c in results
            if f"picard:{manifest_id}" in c.get("subject", "")
        ]

    async def health_check(self) -> bool:
        try:
            import aiohttp

            url = f"{self._base}/a/config/server/info"
            async with aiohttp.ClientSession() as session:
                async with session.get(url, auth=self._auth()) as resp:
                    return resp.status == 200
        except Exception:
            return False
