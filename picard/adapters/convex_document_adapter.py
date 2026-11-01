"""Convex real-time database adapter -- stores chunks as Convex documents.

Uses the Convex HTTP API to call mutations and queries on a deployed Convex
backend. Requires a Convex deployment URL and admin key. The backend must have
a 'chunks' table with fields: token, chunk, manifest_id.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "convex-document"
_API_DOCS_URL  = "https://docs.convex.dev/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ConvexDocumentAdapter(Adapter):

    def __init__(
        self,
        *,
        deployment_url: str = "",
        admin_key: str = "",
    ) -> None:
        self._url = deployment_url.rstrip("/")
        self._key = admin_key

    def _headers(self) -> dict:
        return {
            "Authorization": f"Convex {self._key}",
            "Content-Type": "application/json",
        }

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "convex-db", "edge": "realtime"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        url = f"{self._url}/api/mutation"
        body = {
            "path": "chunks:create",
            "args": {"token": token, "chunk": encoded_chunk, "manifest_id": manifest_id},
            "format": "json",
        }
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json=body, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        doc_id = data.get("value", token)
        loc = json.dumps({"token": token, "doc_id": str(doc_id)})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp
        loc = json.loads(ref.location)
        url = f"{self._url}/api/query"
        body = {
            "path": "chunks:getByToken",
            "args": {"token": loc["token"]},
            "format": "json",
        }
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json=body, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        doc = data.get("value")
        if not doc:
            raise KeyError(f"chunk {loc['token']} not found")
        return doc["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp
        loc = json.loads(ref.location)
        url = f"{self._url}/api/mutation"
        body = {
            "path": "chunks:remove",
            "args": {"token": loc["token"]},
            "format": "json",
        }
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json=body, headers=self._headers()) as r:
                return r.status < 300

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp
        url = f"{self._url}/api/query"
        body = {
            "path": "chunks:listByManifest",
            "args": {"manifest_id": manifest_id},
            "format": "json",
        }
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json=body, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        docs = data.get("value", [])
        return [
            StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": d["token"], "doc_id": str(d.get("_id", ""))}),
            )
            for d in docs
        ]

    async def health_check(self) -> bool:
        if not self._url or not self._key:
            return False
        try:
            import aiohttp
            url = f"{self._url}/api/query"
            body = {"path": "chunks:health", "args": {}, "format": "json"}
            async with aiohttp.ClientSession() as s:
                async with s.post(url, json=body, headers=self._headers()) as r:
                    return r.status < 500
        except Exception:
            return False
