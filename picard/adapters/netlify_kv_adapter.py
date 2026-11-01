"""Netlify Blob Storage adapter -- stores chunks as site blobs.

Uses Netlify's blob storage API to persist chunks per site. Each chunk is stored
as a blob keyed picard-{token} with JSON body containing chunk and manifest_id.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "netlify-kv"
_BASE          = "https://api.netlify.com/api/v1"
_API_DOCS_URL  = "https://docs.netlify.com/api/get-started/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class NetlifyKvAdapter(Adapter):

    def __init__(
        self,
        *,
        token: str = "",
        site_id: str = "",
    ) -> None:
        self._token = token
        self._site = site_id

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
            tags={"substrate": "netlify-blobs", "edge": "serverless"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        key = f"picard-{token}"
        url = f"{_BASE}/sites/{self._site}/blobs/{key}"
        body = {"chunk": encoded_chunk, "manifest_id": manifest_id}
        async with aiohttp.ClientSession() as s:
            async with s.put(url, json=body, headers=self._headers()) as r:
                r.raise_for_status()
        loc = json.dumps({"token": token, "key": key})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp
        loc = json.loads(ref.location)
        url = f"{_BASE}/sites/{self._site}/blobs/{loc['key']}"
        async with aiohttp.ClientSession() as s:
            async with s.get(url, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        return data["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp
        loc = json.loads(ref.location)
        url = f"{_BASE}/sites/{self._site}/blobs/{loc['key']}"
        async with aiohttp.ClientSession() as s:
            async with s.delete(url, headers=self._headers()) as r:
                return r.status < 300

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp
        url = f"{_BASE}/sites/{self._site}/blobs"
        async with aiohttp.ClientSession() as s:
            async with s.get(url, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        refs = []
        for blob in data.get("blobs", []):
            key = blob.get("key", "")
            if not key.startswith("picard-"):
                continue
            token = key.removeprefix("picard-")
            blob_url = f"{_BASE}/sites/{self._site}/blobs/{key}"
            async with aiohttp.ClientSession() as s:
                async with s.get(blob_url, headers=self._headers()) as r2:
                    if r2.status != 200:
                        continue
                    blob_data = await r2.json()
            if blob_data.get("manifest_id") == manifest_id:
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "key": key}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._site:
            return False
        try:
            import aiohttp
            url = f"{_BASE}/sites/{self._site}"
            async with aiohttp.ClientSession() as s:
                async with s.get(url, headers=self._headers()) as r:
                    return r.status < 500
        except Exception:
            return False
