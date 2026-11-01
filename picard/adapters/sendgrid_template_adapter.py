"""SendGrid adapter -- stores chunks in dynamic template subject/body."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "sendgrid-template"
_API_BASE      = "https://api.sendgrid.com/v3"
_API_DOCS_URL  = "https://docs.sendgrid.com/api-reference"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:3169fa28719d9700"
_AUTH_TYPE     = "api-key"


class SendgridTemplateAdapter(Adapter):
    def __init__(self, api_key: str = "", max_chunk_bytes: int = 65536) -> None:
        self._key = api_key
        self._max = max_chunk_bytes
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"Authorization": f"Bearer {self._key}", "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "sendgrid-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{_API_BASE}/templates", json={"name": f"picard-{token}", "generation": "dynamic"}) as r:
            r.raise_for_status()
            data = await r.json()
            template_id = data["id"]
        async with s.post(f"{_API_BASE}/templates/{template_id}/versions", json={"name": "v1", "subject": f"picard-{token}", "plain_content": encoded_chunk, "active": 0}) as r:
            r.raise_for_status()
            vdata = await r.json()
            version_id = vdata["id"]
        loc = json.dumps({"template_id": template_id, "version_id": version_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.get(f"{_API_BASE}/templates/{loc['template_id']}/versions/{loc['version_id']}") as r:
            r.raise_for_status()
            data = await r.json()
        return data.get("plain_content", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.delete(f"{_API_BASE}/templates/{loc['template_id']}") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{_API_BASE}/user/profile") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
