"""Plane.so adapter -- stores chunks in issue description fields."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "plane-issue"
_API_BASE      = "https://api.plane.so/api/v1"
_API_DOCS_URL  = "https://developers.plane.so/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:54d860f1e6607dd9"
_AUTH_TYPE     = "none"


class PlaneIssueAdapter(Adapter):
    def __init__(self, api_key: str = "", workspace_slug: str = "", project_id: str = "", max_chunk_bytes: int = 65536) -> None:
        self._key = api_key
        self._workspace = workspace_slug
        self._project = project_id
        self._max = max_chunk_bytes
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"x-api-key": self._key, "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "plane-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        url = f"{_API_BASE}/workspaces/{self._workspace}/projects/{self._project}/issues/"
        async with s.post(url, json={"name": f"picard-{token}", "description_html": f"<p>{encoded_chunk}</p>"}) as r:
            r.raise_for_status()
            data = await r.json()
            issue_id = data["id"]
        loc = json.dumps({"issue_id": issue_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        url = f"{_API_BASE}/workspaces/{self._workspace}/projects/{self._project}/issues/{loc['issue_id']}/"
        async with s.get(url) as r:
            r.raise_for_status()
            data = await r.json()
        html = data.get("description_html", "")
        return html.replace("<p>", "").replace("</p>", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        url = f"{_API_BASE}/workspaces/{self._workspace}/projects/{self._project}/issues/{loc['issue_id']}/"
        async with s.delete(url) as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{_API_BASE}/workspaces/{self._workspace}/") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
