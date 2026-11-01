"""Freshdesk adapter -- stores chunks in ticket note bodies."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "freshdesk-ticket"
_API_DOCS_URL  = "https://developers.freshdesk.com/api/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:c053c691f5a0ea9f"
_AUTH_TYPE     = "api-key"


class FreshdeskTicketAdapter(Adapter):
    def __init__(self, domain: str = "", api_key: str = "", max_chunk_bytes: int = 65536) -> None:
        self._domain = domain
        self._key = api_key
        self._max = max_chunk_bytes
        self._session = None

    def _base(self) -> str:
        return f"https://{self._domain}.freshdesk.com/api/v2"

    async def _sess(self):
        import aiohttp, base64
        if self._session is None or self._session.closed:
            creds = base64.b64encode(f"{self._key}:X".encode()).decode()
            self._session = aiohttp.ClientSession(headers={"Authorization": f"Basic {creds}", "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "freshdesk-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{self._base()}/tickets", json={"subject": f"picard-{token}", "description": encoded_chunk, "email": "picard@example.com", "priority": 1, "status": 2}) as r:
            r.raise_for_status()
            data = await r.json()
            ticket_id = data["id"]
        loc = json.dumps({"ticket_id": ticket_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.get(f"{self._base()}/tickets/{loc['ticket_id']}") as r:
            r.raise_for_status()
            data = await r.json()
        return data.get("description_text", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.delete(f"{self._base()}/tickets/{loc['ticket_id']}") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._base()}/agents/me") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
