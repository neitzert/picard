"""Zendesk adapter -- stores chunks in support ticket comment bodies."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "zendesk-ticket"
_API_DOCS_URL  = "https://developer.zendesk.com/api-reference/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:fdc5fa416d1d23d3"
_AUTH_TYPE     = "bearer"


class ZendeskTicketAdapter(Adapter):
    def __init__(self, subdomain: str = "", email: str = "", api_token: str = "", max_chunk_bytes: int = 65536) -> None:
        self._subdomain = subdomain
        self._email = email
        self._token = api_token
        self._max = max_chunk_bytes
        self._session = None

    def _base(self) -> str:
        return f"https://{self._subdomain}.zendesk.com/api/v2"

    async def _sess(self):
        import aiohttp, base64
        if self._session is None or self._session.closed:
            creds = base64.b64encode(f"{self._email}/token:{self._token}".encode()).decode()
            self._session = aiohttp.ClientSession(headers={"Authorization": f"Basic {creds}", "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "zendesk-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{self._base()}/tickets.json", json={"ticket": {"subject": f"picard-{token}", "comment": {"body": encoded_chunk}}}) as r:
            r.raise_for_status()
            data = await r.json()
            ticket_id = data["ticket"]["id"]
        loc = json.dumps({"ticket_id": ticket_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.get(f"{self._base()}/tickets/{loc['ticket_id']}/comments.json") as r:
            r.raise_for_status()
            data = await r.json()
        comments = data.get("comments", [])
        return comments[0]["body"] if comments else ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.delete(f"{self._base()}/tickets/{loc['ticket_id']}.json") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._base()}/users/me.json") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
