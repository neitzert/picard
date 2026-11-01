"""Turso (libSQL) adapter -- stores chunks in a Turso serverless SQLite database.

Uses the Turso HTTP API to execute SQL over HTTPS.  Each chunk is a row in
the ``picard_chunks`` table.

Requires: pip install httpx
Environment: TURSO_DB_URL, TURSO_AUTH_TOKEN
"""

from __future__ import annotations

import json
import os
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "turso"
_API_DOCS_URL  = 'https://docs.turso.tech/sdk/http/reference'
_API_VERSION   = 'v1'
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = 'bearer'


class TursoAdapter(Adapter):
    """Scatter chunks into a Turso libSQL database."""

    def __init__(
        self,
        db_url: str | None = None,
        auth_token: str | None = None,
        *,
        max_chunk_bytes: int = 500_000_000,
    ) -> None:
        self._db_url = (db_url or os.environ.get("TURSO_DB_URL", "")).rstrip("/")
        self._token = auth_token or os.environ.get("TURSO_AUTH_TOKEN", "")
        self._max = max_chunk_bytes
        self._session = None
        self._initialized = False

    async def _get_session(self):
        if self._session is not None:
            return self._session
        import httpx

        self._session = httpx.AsyncClient(
            headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
            }
        )
        return self._session

    async def _exec(self, *statements: dict) -> list:
        session = await self._get_session()
        payload = {"requests": [{"type": "execute", "stmt": s} for s in statements]}
        resp = await session.post(f"{self._db_url}/v2/pipeline", json=payload)
        resp.raise_for_status()
        return resp.json().get("results", [])

    async def _ensure_table(self):
        if self._initialized:
            return
        await self._exec(
            {
                "sql": (
                    "CREATE TABLE IF NOT EXISTS picard_chunks ("
                    "manifest_id TEXT NOT NULL,"
                    "block_index INTEGER NOT NULL,"
                    "chunk_index INTEGER NOT NULL,"
                    "data TEXT NOT NULL,"
                    "PRIMARY KEY (manifest_id, block_index, chunk_index)"
                    ")"
                )
            }
        )
        self._initialized = True

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=1_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        await self._ensure_table()
        chunk = Chunk.decode(encoded_chunk)
        await self._exec(
            {
                "sql": (
                    "INSERT OR REPLACE INTO picard_chunks "
                    "(manifest_id, block_index, chunk_index, data) VALUES (?, ?, ?, ?)"
                ),
                "args": [
                    {"type": "text", "value": chunk.manifest_id},
                    {"type": "integer", "value": str(chunk.block_index)},
                    {"type": "integer", "value": str(chunk.chunk_index)},
                    {"type": "text", "value": encoded_chunk},
                ],
            }
        )
        loc = json.dumps(
            {
                "manifest_id": chunk.manifest_id,
                "block_index": chunk.block_index,
                "chunk_index": chunk.chunk_index,
            }
        )
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        await self._ensure_table()
        loc = json.loads(ref.location)
        results = await self._exec(
            {
                "sql": (
                    "SELECT data FROM picard_chunks "
                    "WHERE manifest_id=? AND block_index=? AND chunk_index=?"
                ),
                "args": [
                    {"type": "text", "value": loc["manifest_id"]},
                    {"type": "integer", "value": str(loc["block_index"])},
                    {"type": "integer", "value": str(loc["chunk_index"])},
                ],
            }
        )
        rows = results[0].get("response", {}).get("result", {}).get("rows", [])
        if not rows:
            raise ValueError(f"chunk not found: {ref.location}")
        return rows[0][0]["value"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        await self._ensure_table()
        loc = json.loads(ref.location)
        await self._exec(
            {
                "sql": (
                    "DELETE FROM picard_chunks "
                    "WHERE manifest_id=? AND block_index=? AND chunk_index=?"
                ),
                "args": [
                    {"type": "text", "value": loc["manifest_id"]},
                    {"type": "integer", "value": str(loc["block_index"])},
                    {"type": "integer", "value": str(loc["chunk_index"])},
                ],
            }
        )
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        await self._ensure_table()
        results = await self._exec(
            {
                "sql": (
                    "SELECT manifest_id, block_index, chunk_index FROM picard_chunks "
                    "WHERE manifest_id=?"
                ),
                "args": [{"type": "text", "value": manifest_id}],
            }
        )
        rows = results[0].get("response", {}).get("result", {}).get("rows", [])
        return [
            StoredChunkRef(
                adapter_name=_ADAPTER_NAME,
                location=json.dumps(
                    {
                        "manifest_id": r[0]["value"],
                        "block_index": int(r[1]["value"]),
                        "chunk_index": int(r[2]["value"]),
                    }
                ),
            )
            for r in rows
        ]

    async def close(self) -> None:
        if self._session is not None:
            await self._session.aclose()
            self._session = None

    async def health_check(self) -> bool:
        try:
            await self._ensure_table()
            return True
        except Exception:
            return False
