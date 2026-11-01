"""WhatsApp Cloud API adapter -- stores chunks as WhatsApp messages via Meta API."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "whatsapp-cloud-api"
_BASE = "https://graph.facebook.com/v18.0"
_API_DOCS_URL  = "https://developers.facebook.com/docs/whatsapp/"
_API_VERSION   = "v18.0"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:e4b02676291427c1"
_AUTH_TYPE     = "none"


def _manifest_from(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class WhatsAppCloudApiAdapter(Adapter):
    """Stores chunks as WhatsApp text messages. Read-back uses in-process registry
    since the WhatsApp Cloud API has no message retrieval endpoint."""

    def __init__(
        self,
        *,
        phone_number_id: str = "",
        access_token: str = "",
        recipient: str = "",
    ) -> None:
        self._phone_id = phone_number_id
        self._token = access_token
        self._recipient = recipient
        self._reg: dict[str, dict] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=4096,
            persistent=False,
            ordered=False,
            rate_limit_per_min=20,
            tags={"substrate": "whatsapp-message", "requires": "aiohttp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from(encoded_chunk)
        self._reg[token] = {"chunk": encoded_chunk, "manifest_id": manifest_id}
        if self._phone_id and self._token and self._recipient:
            sess = await self._sess()
            headers = {"Authorization": f"Bearer {self._token}"}
            payload = {
                "messaging_product": "whatsapp",
                "to": self._recipient,
                "type": "text",
                "text": {"body": f"PICARD:{token}:{manifest_id}\n{encoded_chunk}"},
            }
            async with sess.post(
                f"{_BASE}/{self._phone_id}/messages",
                json=payload,
                headers=headers,
            ) as r:
                pass
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "manifest_id": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]["chunk"]
        raise KeyError(f"chunk {token} not found")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        existed = token in self._reg
        self._reg.pop(token, None)
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": t, "manifest_id": manifest_id}),
            )
            for t, e in self._reg.items()
            if e["manifest_id"] == manifest_id
        ]

    async def health_check(self) -> bool:
        if not self._phone_id or not self._token:
            return False
        try:
            sess = await self._sess()
            headers = {"Authorization": f"Bearer {self._token}"}
            async with sess.get(
                f"{_BASE}/{self._phone_id}",
                headers=headers,
            ) as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
