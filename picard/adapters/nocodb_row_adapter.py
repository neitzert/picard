"""NocoDB row adapter -- stores chunks as NocoDB table rows.

Requires: aiohttp, NocoDB API token and table ID.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "nocodb-row"
_API_DOCS_URL  = "https://docs.nocodb.com/developer-resources/rest-apis/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:0634d86eca10251c"
_AUTH_TYPE     = "api-key"


class NocodbRowAdapter(Adapter):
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
            tags={"substrate": "nocodb-row", "category": "database"},
        )

    def _headers(self) -> dict:
        return {"xc-auth": self._api_token, "Content-Type": "application/json"}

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
                f"{self._api_url}/api/v1/db/data/noco/{self._table_id}",
                json=data,
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()
                body = await resp.json()
                row_id = str(body.get("Id", body.get("id", token)))

        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "row_id": row_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self._api_url}/api/v1/db/data/noco/{self._table_id}/{loc['row_id']}",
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
                    f"{self._api_url}/api/v1/db/data/noco/{self._table_id}/{loc['row_id']}",
                    headers=self._headers(),
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    return resp.status < 400
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self._api_url}/api/v1/db/data/noco/{self._table_id}",
                params={"where": f"(ManifestId,eq,{manifest_id})", "limit": 100},
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status >= 400:
                    return refs
                body = await resp.json()
                for row in body.get("list", []):
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"token": row.get("Token", ""), "row_id": str(row.get("Id", ""))}),
                    ))
        return refs

    async def health_check(self) -> bool:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self._api_url}/api/v1/db/meta/projects/",
                    headers=self._headers(),
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    return resp.status < 500
        except Exception:
            return False
