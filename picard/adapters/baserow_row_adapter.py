"""Baserow row adapter -- stores chunks as Baserow table rows.

Requires: aiohttp, Baserow API token and table ID.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "baserow-row"
_API_DOCS_URL  = "https://baserow.io/docs/apis/rest-api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:2ecb5b8b53a048c0"
_AUTH_TYPE     = "bearer"


class BaserowRowAdapter(Adapter):
    def __init__(self, api_url: str, api_token: str, table_id: str) -> None:
        self._api_url = api_url.rstrip("/")
        self._api_token = api_token
        self._table_id = table_id

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "baserow-row", "category": "database"},
        )

    def _headers(self) -> dict:
        return {
            "Authorization": f"Token {self._api_token}",
            "Content-Type": "application/json",
        }

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = str(uuid.uuid4()).replace("-", "")[:16]
        manifest_id = ""
        try:
            from picard.chunker import Chunk
            manifest_id = Chunk.decode(encoded_chunk).manifest_id
        except Exception:
            pass

        data = {"Token": token, "Chunk": encoded_chunk, "ManifestId": manifest_id}
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self._api_url}/api/database/rows/table/{self._table_id}/",
                json=data,
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()
                body = await resp.json()
                row_id = str(body["id"])

        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "row_id": row_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self._api_url}/api/database/rows/table/{self._table_id}/{loc['row_id']}/",
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()
                body = await resp.json()
                return body["Chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            async with aiohttp.ClientSession() as session:
                async with session.delete(
                    f"{self._api_url}/api/database/rows/table/{self._table_id}/{loc['row_id']}/",
                    headers=self._headers(),
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    return resp.status in (200, 204)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self._api_url}/api/database/rows/table/{self._table_id}/",
                params={"filter__ManifestId__equal": manifest_id, "size": 100},
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status >= 400:
                    return refs
                body = await resp.json()
                for row in body.get("results", []):
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"token": row.get("Token", ""), "row_id": str(row["id"])}),
                    ))
        return refs

    async def health_check(self) -> bool:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self._api_url}/api/database/tables/{self._table_id}/",
                    headers=self._headers(),
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    return resp.status < 500
        except Exception:
            return False
