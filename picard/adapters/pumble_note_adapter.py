from __future__ import annotations

import base64
import json
import os
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_ADAPTER_NAME = "pumble-note"
_BASE = "https://api.pumble.com/v1"
_TOKEN_ENV     = "PUMBLE_TOKEN"
_API_DOCS_URL  = "https://pumble.com/help/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


@register_adapter
class PumbleNoteAdapter(Adapter):
    """Stores chunks as Pumble message body text."""

    def __init__(self, api_token: str = "", **kwargs) -> None:
        self._token = api_token or os.getenv(_TOKEN_ENV, "")

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk_id = uuid.uuid4().hex
        async with aiohttp.ClientSession() as s:
            async with s.post(
                f"{_BASE}/messages",
                headers=self._headers(),
                json={"text": encoded_chunk, "id": chunk_id},
            ) as r:
                r.raise_for_status()
                data = await r.json()
        msg_id = data.get("id") or chunk_id
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"id": msg_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as s:
            async with s.get(
                f"{_BASE}/messages/{loc['id']}",
                headers=self._headers(),
            ) as r:
                r.raise_for_status()
                data = await r.json()
        return data.get("text", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as s:
            async with s.delete(
                f"{_BASE}/messages/{loc['id']}",
                headers=self._headers(),
            ) as r:
                return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        async with aiohttp.ClientSession() as s:
            async with s.get(
                f"{_BASE}/messages",
                headers=self._headers(),
                params={"q": manifest_id},
            ) as r:
                r.raise_for_status()
                data = await r.json()
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"id": m["id"]}))
            for m in data.get("messages", [])
            if manifest_id in m.get("text", "")
        ]

    async def health_check(self) -> bool:
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(f"{_BASE}/me", headers=self._headers()) as r:
                    return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            ttl_seconds=None,
            rate_limit_per_min=60,
            tags=["saas", "pumble", "messaging"],
        )
