"""Deno Deploy KV adapter -- stores chunks in Deno Deploy KV store.

Uses the Deno Deploy KV REST API to store chunks. Keys are structured as
["picard", manifest_id, token] tuples. Requires a Deno Deploy API token
and database ID from deploy.deno.com.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "deno-kv"
_BASE          = "https://api.deno.com/databases"
_API_DOCS_URL  = "https://docs.deno.com/deploy/api/rest/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:e2557c940ad5a2cb"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class DenoKvAdapter(Adapter):

    def __init__(
        self,
        *,
        token: str = "",
        database_id: str = "",
    ) -> None:
        self._token = token
        self._db = database_id

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "deno-kv", "edge": "serverless"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        url = f"{_BASE}/{self._db}/datastore/entries"
        body = {
            "key": ["picard", manifest_id, token],
            "value": {"type": "string", "value": encoded_chunk},
        }
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json=body, headers=self._headers()) as r:
                r.raise_for_status()
        loc = json.dumps({"token": token, "manifest_id": manifest_id})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp
        loc = json.loads(ref.location)
        token = loc["token"]
        manifest_id = loc["manifest_id"]
        key_str = json.dumps(["picard", manifest_id, token])
        url = f"{_BASE}/{self._db}/datastore/entries?key={key_str}"
        async with aiohttp.ClientSession() as s:
            async with s.get(url, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        return data["value"]["value"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp
        loc = json.loads(ref.location)
        key_str = json.dumps(["picard", loc["manifest_id"], loc["token"]])
        url = f"{_BASE}/{self._db}/datastore/entries?key={key_str}"
        async with aiohttp.ClientSession() as s:
            async with s.delete(url, headers=self._headers()) as r:
                return r.status < 300

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp
        prefix = json.dumps(["picard", manifest_id])
        url = f"{_BASE}/{self._db}/datastore/entries?prefix={prefix}"
        async with aiohttp.ClientSession() as s:
            async with s.get(url, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        refs = []
        for entry in data.get("entries", []):
            key = entry["key"]
            if len(key) >= 3:
                token = key[2]
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "manifest_id": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._db:
            return False
        try:
            import aiohttp
            url = f"{_BASE}/{self._db}"
            async with aiohttp.ClientSession() as s:
                async with s.get(url, headers=self._headers()) as r:
                    return r.status < 500
        except Exception:
            return False
