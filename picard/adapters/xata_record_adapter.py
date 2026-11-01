"""Xata serverless database adapter -- stores chunks as table records.

Uses the Xata Data API to insert/query records in a chunks table. Table must
exist in the Xata workspace with columns: token (text), chunk (text), manifest_id (text).
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "xata-record"
_API_DOCS_URL  = "https://xata.io/docs/api-reference"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:4a058b0e3f179333"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class XataRecordAdapter(Adapter):

    def __init__(
        self,
        *,
        api_key: str = "",
        workspace_url: str = "",
        db_name: str = "picard",
        branch: str = "main",
        table: str = "chunks",
    ) -> None:
        self._api_key = api_key
        self._workspace_url = workspace_url.rstrip("/")
        self._db = db_name
        self._branch = branch
        self._table = table

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    def _base_url(self) -> str:
        return f"{self._workspace_url}/db/{self._db}:{self._branch}/tables/{self._table}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "xata-db", "edge": "serverless"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        url = f"{self._base_url()}/data"
        body = {"token": token, "chunk": encoded_chunk, "manifest_id": manifest_id}
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json=body, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        record_id = data.get("id", token)
        loc = json.dumps({"token": token, "record_id": record_id})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp
        loc = json.loads(ref.location)
        record_id = loc["record_id"]
        url = f"{self._base_url()}/data/{record_id}"
        async with aiohttp.ClientSession() as s:
            async with s.get(url, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        return data["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp
        loc = json.loads(ref.location)
        record_id = loc["record_id"]
        url = f"{self._base_url()}/data/{record_id}"
        async with aiohttp.ClientSession() as s:
            async with s.delete(url, headers=self._headers()) as r:
                return r.status < 300

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp
        url = f"{self._base_url()}/query"
        body = {
            "filter": {"manifest_id": manifest_id},
            "columns": ["id", "token"],
        }
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json=body, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        refs = []
        for rec in data.get("records", []):
            refs.append(StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": rec["token"], "record_id": rec["id"]}),
            ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_key or not self._workspace_url:
            return False
        try:
            import aiohttp
            url = f"{self._workspace_url}/db/{self._db}:{self._branch}"
            async with aiohttp.ClientSession() as s:
                async with s.get(url, headers=self._headers()) as r:
                    return r.status < 500
        except Exception:
            return False
