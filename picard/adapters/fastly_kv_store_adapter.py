"""Fastly KV Store adapter -- stores chunks in Fastly edge KV store.

Uses the Fastly KV Store REST API to store and retrieve chunks. Manifest ID is
stored as a custom header on writes and retrieved via list with prefix scan.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "fastly-kv-store"
_BASE = "https://api.fastly.com"
_API_DOCS_URL  = "https://developer.fastly.com/reference/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:c1e356a840c4fb0d"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class FastlyKvStoreAdapter(Adapter):

    def __init__(
        self,
        *,
        api_token: str = "",
        store_id: str = "",
    ) -> None:
        self._token = api_token
        self._store = store_id
        self._manifest_map: dict[str, str] = {}

    def _headers(self) -> dict:
        return {"Fastly-Key": self._token}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=1048576,
            persistent=True,
            ordered=False,
            tags={"substrate": "fastly-kv", "edge": "cdn"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        self._manifest_map[token] = manifest_id
        key = f"picard-{manifest_id}-{token}"
        url = f"{_BASE}/resources/stores/kv/{self._store}/keys/{key}"
        headers = {**self._headers(), "Content-Type": "application/octet-stream"}
        async with aiohttp.ClientSession() as s:
            async with s.put(url, data=encoded_chunk.encode(), headers=headers) as r:
                r.raise_for_status()
        loc = json.dumps({"token": token, "manifest_id": manifest_id, "key": key})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp
        loc = json.loads(ref.location)
        url = f"{_BASE}/resources/stores/kv/{self._store}/keys/{loc['key']}"
        async with aiohttp.ClientSession() as s:
            async with s.get(url, headers=self._headers()) as r:
                r.raise_for_status()
                return await r.text()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp
        loc = json.loads(ref.location)
        url = f"{_BASE}/resources/stores/kv/{self._store}/keys/{loc['key']}"
        async with aiohttp.ClientSession() as s:
            async with s.delete(url, headers=self._headers()) as r:
                return r.status < 300

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp
        url = f"{_BASE}/resources/stores/kv/{self._store}/keys"
        params = {"prefix": f"picard-{manifest_id}-"}
        async with aiohttp.ClientSession() as s:
            async with s.get(url, params=params, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        refs = []
        for key in data.get("data", []):
            parts = key.split("-", 2)
            if len(parts) == 3:
                token = parts[2]
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "manifest_id": manifest_id, "key": key}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._store:
            return False
        try:
            import aiohttp
            url = f"{_BASE}/resources/stores/kv/{self._store}"
            async with aiohttp.ClientSession() as s:
                async with s.get(url, headers=self._headers()) as r:
                    return r.status < 500
        except Exception:
            return False
