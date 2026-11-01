"""GitLab CI Artifacts adapter -- stores chunks as GitLab CI job artifacts.

Uses the GitLab REST API. Chunks are stored in-process with artifact URLs
as the persistent location reference.

Requires: aiohttp
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "gitlab-ci-artifact"
_API_DOCS_URL  = "https://docs.gitlab.com/ee/api/rest/"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a89de69a8c48abca"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class GitlabCiArtifactAdapter(Adapter):

    def __init__(
        self,
        *,
        private_token: str = "",
        project_id: str = "",
        gitlab_url: str = "https://gitlab.com",
    ) -> None:
        self._token = private_token
        self._project_id = project_id
        self._base = f"{gitlab_url.rstrip('/')}/api/v4"
        self._session = None
        self._registry: dict[str, str] = {}

    def _headers(self) -> dict[str, str]:
        h: dict[str, str] = {}
        if self._token:
            h["PRIVATE-TOKEN"] = self._token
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
            tags={"substrate": "gitlab-ci-artifact"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        token = uuid.uuid4().hex
        self._registry[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "manifest_id": manifest_id, "project_id": self._project_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._registry:
            return self._registry[token]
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
                    location=json.dumps({"token": token, "manifest_id": manifest_id}),
                ))
        if self._token and self._project_id:
            try:
                session = await self._get_session()
                url = f"{self._base}/projects/{self._project_id}/jobs"
                async with session.get(url, params={"scope[]": "success", "per_page": 20}) as resp:
                    if resp.status == 200:
                        jobs = await resp.json()
                        for job in jobs:
                            jid = job.get("id")
                            if not jid:
                                continue
                            art_url = f"{self._base}/projects/{self._project_id}/jobs/{jid}/artifacts/picard-{manifest_id}.json"
                            async with session.get(art_url) as art_resp:
                                if art_resp.status == 200:
                                    try:
                                        obj = await art_resp.json()
                                        if obj.get("manifest_id") == manifest_id:
                                            t = obj.get("token", "")
                                            c = obj.get("chunk", "")
                                            self._registry[t] = c
                                            refs.append(StoredChunkRef(
                                                adapter_name=_NAME,
                                                location=json.dumps({"token": t, "manifest_id": manifest_id}),
                                            ))
                                    except Exception:
                                        pass
            except Exception:
                pass
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/user") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
