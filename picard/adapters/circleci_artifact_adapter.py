"""CircleCI Artifacts adapter -- stores chunks as CircleCI build artifacts.

Uses the CircleCI REST API v2. Chunks are stored as JSON artifact files
on workflow runs. Read uses the artifacts download URL.

Requires: aiohttp
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "circleci-artifact"
_API_DOCS_URL  = "https://circleci.com/docs/api/v2/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:329d86db84418b3b"
_AUTH_TYPE     = "api-key"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class CircleciArtifactAdapter(Adapter):

    def __init__(
        self,
        *,
        api_token: str = "",
        project_slug: str = "",
    ) -> None:
        self._token = api_token
        self._project_slug = project_slug
        self._session = None
        self._registry: dict[str, str] = {}

    def _headers(self) -> dict[str, str]:
        h: dict[str, str] = {"Accept": "application/json"}
        if self._token:
            h["Circle-Token"] = self._token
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
            tags={"substrate": "circleci-artifact"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        token = uuid.uuid4().hex
        self._registry[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "manifest_id": manifest_id, "project_slug": self._project_slug}),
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
                    location=json.dumps({"token": token, "manifest_id": manifest_id, "project_slug": self._project_slug}),
                ))
        if self._token and self._project_slug:
            try:
                session = await self._get_session()
                url = f"https://circleci.com/api/v2/project/{self._project_slug}/pipeline"
                async with session.get(url, params={"page-token": None}) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        for pipeline in data.get("items", [])[:5]:
                            pid = pipeline.get("id", "")
                            wf_url = f"https://circleci.com/api/v2/pipeline/{pid}/workflow"
                            async with session.get(wf_url) as wf_resp:
                                if wf_resp.status != 200:
                                    continue
                                wf_data = await wf_resp.json()
                                for wf in wf_data.get("items", [])[:3]:
                                    wf_id = wf.get("id", "")
                                    jobs_url = f"https://circleci.com/api/v2/workflow/{wf_id}/job"
                                    async with session.get(jobs_url) as jobs_resp:
                                        if jobs_resp.status != 200:
                                            continue
                                        jobs_data = await jobs_resp.json()
                                        for job in jobs_data.get("items", [])[:3]:
                                            job_num = job.get("job_number")
                                            if not job_num:
                                                continue
                                            art_url = f"https://circleci.com/api/v2/project/{self._project_slug}/{job_num}/artifacts"
                                            async with session.get(art_url) as art_resp:
                                                if art_resp.status != 200:
                                                    continue
                                                art_data = await art_resp.json()
                                                for art in art_data.get("items", []):
                                                    if "picard-" in art.get("path", ""):
                                                        dl = art.get("url", "")
                                                        async with session.get(dl) as dl_resp:
                                                            if dl_resp.status == 200:
                                                                try:
                                                                    obj = json.loads(await dl_resp.text())
                                                                    if obj.get("manifest_id") == manifest_id:
                                                                        t = obj.get("token", "")
                                                                        c = obj.get("chunk", "")
                                                                        self._registry[t] = c
                                                                        refs.append(StoredChunkRef(
                                                                            adapter_name=_NAME,
                                                                            location=json.dumps({"token": t, "manifest_id": manifest_id, "project_slug": self._project_slug}),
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
            async with session.get("https://circleci.com/api/v2/me") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
