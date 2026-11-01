"""
bytebase-comment adapter -- stores chunks in Bytebase via REST API.
"""
from __future__ import annotations
import json, os
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "bytebase-comment"
_TOKEN_ENV     = "BYTEBASE_SERVICE_KEY"
_API_DOCS_URL  = "https://api.bytebase.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"
_BASE = "https://bytebase-host/v1"
_PATH = "/projects/proj/sheets"
_ID_FIELD = "name"
_NOTE_KEY = "content"


class BytebaseCommentAdapter(Adapter):
    """Store chunks in Bytebase content field via REST API."""

    def __init__(self, api_token: str = "", *, max_chunk_bytes: int = 65_536) -> None:
        self._token = api_token or os.environ.get(_TOKEN_ENV, "")
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={'substrate': 'lang-comment', 'format': 'json'},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        headers = {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}
        payload = {_NOTE_KEY: encoded_chunk}
        async with aiohttp.ClientSession() as session:
            async with session.post(
                _BASE + _PATH,
                headers=headers,
                json=payload,
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()
        item_id = data.get(_ID_FIELD) or data.get("id") or data.get("ID") or data.get("name")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": str(item_id)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        item_id = loc["id"]
        headers = {"Authorization": f"Bearer {self._token}"}
        async with aiohttp.ClientSession() as session:
            async with session.get(
                _BASE + _PATH + "/" + item_id,
                headers=headers,
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()
        return data.get(_NOTE_KEY) or data.get("content") or data.get("body") or ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        item_id = loc["id"]
        headers = {"Authorization": f"Bearer {self._token}"}
        async with aiohttp.ClientSession() as session:
            async with session.delete(
                _BASE + _PATH + "/" + item_id,
                headers=headers,
            ) as resp:
                return resp.status < 400

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        headers = {"Authorization": f"Bearer {self._token}"}
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(_BASE + _PATH, headers=headers) as resp:
                    if resp.status >= 400:
                        return []
                    items = await resp.json()
        except Exception:
            return []
        if isinstance(items, dict):
            items = items.get("items") or items.get("data") or items.get("results") or []
        if not isinstance(items, list):
            return []
        refs = []
        for item in items:
            val = item.get(_NOTE_KEY) or item.get("content") or item.get("body") or ""
            if manifest_id in str(val):
                iid = item.get(_ID_FIELD) or item.get("id") or item.get("ID")
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": str(iid)})))
        return refs

    async def health_check(self) -> bool:
        headers = {"Authorization": f"Bearer {self._token}"}
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(_BASE + _PATH, headers=headers) as resp:
                    return resp.status < 500
        except Exception:
            return False

    async def close(self) -> None:
        pass
