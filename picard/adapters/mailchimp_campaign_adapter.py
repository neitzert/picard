"""Mailchimp adapter -- stores chunks in campaign content."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "mailchimp-campaign"
_API_DOCS_URL  = "https://mailchimp.com/developer/marketing/api/"
_API_VERSION   = "3.0"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:dfcd8e97e200293b"
_AUTH_TYPE     = "api-key"


class MailchimpCampaignAdapter(Adapter):
    def __init__(self, api_key: str = "", server_prefix: str = "us1", list_id: str = "", max_chunk_bytes: int = 65536) -> None:
        self._key = api_key
        self._server = server_prefix
        self._list_id = list_id
        self._max = max_chunk_bytes
        self._session = None

    def _base(self) -> str:
        return f"https://{self._server}.api.mailchimp.com/3.0"

    async def _sess(self):
        import aiohttp, base64
        if self._session is None or self._session.closed:
            creds = base64.b64encode(f"anystring:{self._key}".encode()).decode()
            self._session = aiohttp.ClientSession(headers={"Authorization": f"Basic {creds}", "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "mailchimp-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{self._base()}/campaigns", json={"type": "plaintext", "recipients": {"list_id": self._list_id}, "settings": {"subject_line": f"picard-{token}", "from_name": "PICARD", "reply_to": "picard@example.com"}}) as r:
            r.raise_for_status()
            data = await r.json()
            campaign_id = data["id"]
        async with s.put(f"{self._base()}/campaigns/{campaign_id}/content", json={"plain_text": encoded_chunk}) as r:
            r.raise_for_status()
        loc = json.dumps({"campaign_id": campaign_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.get(f"{self._base()}/campaigns/{loc['campaign_id']}/content") as r:
            r.raise_for_status()
            data = await r.json()
        return data.get("plain_text", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.delete(f"{self._base()}/campaigns/{loc['campaign_id']}") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._base()}/ping") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
