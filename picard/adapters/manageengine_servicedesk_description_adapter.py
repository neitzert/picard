"""
ManageengineServicedeskDescriptionAdapter adapter -- stores chunks via Manageengine Servicedesk Description REST API.
"""
from __future__ import annotations
import aiohttp, json, os, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME = "manageengine-servicedesk-description"
_BASE = "https://api.manageengineservicedesk.com/v1"
_TOKEN_ENV     = "MANAGEENGINE_SERVICEDESK_TOKEN"
_API_DOCS_URL  = "https://www.manageengine.com/products/service-desk/sdpod-v3-api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:146e46ef8451e78d"
_AUTH_TYPE     = "bearer"


@register_adapter
class ManageengineServicedeskDescriptionAdapter(Adapter):
    """Stores PICARD chunks in Manageengine Servicedesk Description."""

    def __init__(self, api_token: str = "") -> None:
        self._token = api_token or os.getenv(_TOKEN_ENV, "")

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "saas", "category": "saas"},
        )

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk_id = uuid.uuid4().hex
        async with aiohttp.ClientSession() as s:
            async with s.post(
                f"{_BASE}/notes",
                headers=self._headers(),
                json={"content": encoded_chunk, "id": chunk_id},
            ) as r:
                r.raise_for_status()
                data = await r.json()
        note_id = data.get("id") or data.get("data", {}).get("id") or chunk_id
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": note_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as s:
            async with s.get(
                f"{_BASE}/notes/{loc['id']}",
                headers=self._headers(),
            ) as r:
                r.raise_for_status()
                data = await r.json()
        return data.get("content") or data.get("data", {}).get("content", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as s:
            async with s.delete(
                f"{_BASE}/notes/{loc['id']}",
                headers=self._headers(),
            ) as r:
                return r.status < 400

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        async with aiohttp.ClientSession() as s:
            async with s.get(
                f"{_BASE}/notes",
                headers=self._headers(),
                params={"limit": 200},
            ) as r:
                if r.status >= 400:
                    return []
                data = await r.json()
        items = data if isinstance(data, list) else data.get("data", data.get("notes", data.get("items", [])))
        refs = []
        for item in items:
            content = item.get("content", "") or item.get("body", "") or item.get("text", "")
            if manifest_id in content:
                note_id = item.get("id", "")
                if note_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": note_id})))
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(
                    f"{_BASE}/notes",
                    headers=self._headers(),
                    params={"limit": 1},
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as r:
                    return r.status < 500
        except Exception:
            return False

    async def close(self) -> None:
        pass
