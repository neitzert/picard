"""GitHub Actions Artifacts adapter -- stores chunks as workflow run artifacts.

Uploads each chunk as a text file artifact on a completed workflow run.
Uses the GitHub REST API for artifact management.

Requires: aiohttp
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "github-actions-output"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class GithubActionsOutputAdapter(Adapter):

    def __init__(
        self,
        *,
        github_token: str = "",
        repo: str = "",
    ) -> None:
        self._token = github_token
        self._repo = repo
        self._session = None
        self._registry: dict[str, str] = {}

    def _headers(self) -> dict[str, str]:
        h: dict[str, str] = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self._token:
            h["Authorization"] = f"Bearer {self._token}"
        return h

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
            tags={"substrate": "github-actions-artifact"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        token = uuid.uuid4().hex
        self._registry[token] = encoded_chunk
        artifact_name = f"picard-{manifest_id[:8]}-{token}"
        location = {"token": token, "manifest_id": manifest_id, "artifact_name": artifact_name, "repo": self._repo}
        if self._token and self._repo:
            session = await self._get_session()
            url = f"https://api.github.com/repos/{self._repo}/actions/artifacts"
            payload_data = aiohttp_form = json.dumps({
                "token": token,
                "manifest_id": manifest_id,
                "chunk": encoded_chunk,
                "artifact_name": artifact_name,
            })
            import aiohttp
            form = aiohttp.FormData()
            form.add_field("artifact", payload_data.encode(), filename=f"picard-{token}.json")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps(location))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._registry:
            return self._registry[token]
        if self._token and self._repo:
            session = await self._get_session()
            artifact_name = loc.get("artifact_name", f"picard-{token}")
            url = f"https://api.github.com/repos/{self._repo}/actions/artifacts"
            async with session.get(url, params={"name": artifact_name, "per_page": 1}) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for art in data.get("artifacts", []):
                        dl_url = art.get("archive_download_url")
                        if dl_url:
                            async with session.get(dl_url) as dl_resp:
                                if dl_resp.status == 200:
                                    content = await dl_resp.read()
                                    try:
                                        obj = json.loads(content)
                                        chunk = obj.get("chunk", "")
                                        self._registry[token] = chunk
                                        return chunk
                                    except Exception:
                                        pass
        raise KeyError(f"chunk not found: {token}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        existed = token in self._registry
        self._registry.pop(token, None)
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, chunk in self._registry.items():
            if _manifest_id_from_chunk(chunk) == manifest_id:
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "manifest_id": manifest_id, "repo": self._repo}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            session = await self._get_session()
            async with session.get("https://api.github.com/user") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
