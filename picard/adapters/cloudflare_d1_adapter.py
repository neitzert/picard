"""cloudflare-d1 adapter -- stores chunks in a Cloudflare D1 SQL database.

Requires: aiohttp
Credentials: CF_API_TOKEN, CF_ACCOUNT_ID, CF_D1_DATABASE_ID
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "cloudflare-d1"
_BASE          = "https://api.cloudflare.com/client/v4"
_API_DOCS_URL  = "https://developers.cloudflare.com/api/"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"
_TABLE = "picard_chunks"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class CloudflareD1Adapter(Adapter):
    """Store chunks in a Cloudflare D1 database via SQL."""

    def __init__(
        self,
        *,
        api_token: str = "",
        account_id: str = "",
        database_id: str = "",
    ) -> None:
        self._token = api_token or os.getenv("CF_API_TOKEN", "")
        self._account = account_id or os.getenv("CF_ACCOUNT_ID", "")
        self._db = database_id or os.getenv("CF_D1_DATABASE_ID", "")
        self._initialized = False

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    def _url(self) -> str:
        return f"{_BASE}/accounts/{self._account}/d1/database/{self._db}/query"

    async def _query(self, sql: str, params: list | None = None):
        import aiohttp

        body = {"sql": sql}
        if params:
            body["params"] = params
        async with aiohttp.ClientSession() as session:
            async with session.post(self._url(), json=body, headers=self._headers()) as resp:
                resp.raise_for_status()
                return await resp.json()

    async def _ensure_table(self) -> None:
        if self._initialized:
            return
        await self._query(
            f"CREATE TABLE IF NOT EXISTS {_TABLE} "
            "(chunk_id TEXT PRIMARY KEY, manifest_id TEXT, data TEXT)"
        )
        self._initialized = True

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=1 * 1024 * 1024,
            persistent=True,
            ordered=False,
            rate_limit_per_min=100,
            tags={"substrate": "cloudflare-d1", "type": "cdn-sql"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        await self._ensure_table()
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_id = uuid.uuid4().hex
        await self._query(
            f"INSERT INTO {_TABLE} (chunk_id, manifest_id, data) VALUES (?, ?, ?)",
            [chunk_id, manifest_id, encoded_chunk],
        )
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"chunk_id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        chunk_id = json.loads(ref.location)["chunk_id"]
        result = await self._query(
            f"SELECT data FROM {_TABLE} WHERE chunk_id = ?", [chunk_id]
        )
        rows = result.get("result", [{}])[0].get("results", [])
        if not rows:
            raise KeyError(f"chunk {chunk_id} not found")
        return rows[0]["data"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        chunk_id = json.loads(ref.location)["chunk_id"]
        result = await self._query(
            f"DELETE FROM {_TABLE} WHERE chunk_id = ?", [chunk_id]
        )
        meta = result.get("result", [{}])[0].get("meta", {})
        return meta.get("rows_written", 0) > 0

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        await self._ensure_table()
        result = await self._query(
            f"SELECT chunk_id FROM {_TABLE} WHERE manifest_id = ?", [manifest_id]
        )
        rows = result.get("result", [{}])[0].get("results", [])
        return [
            StoredChunkRef(adapter_name=_NAME, location=json.dumps({"chunk_id": r["chunk_id"]}))
            for r in rows
        ]

    async def health_check(self) -> bool:
        try:
            result = await self._query("SELECT 1")
            return bool(result.get("result"))
        except Exception:
            return False
