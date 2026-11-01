"""Neon serverless Postgres adapter -- stores chunks in a Neon database.

Uses asyncpg to connect.  Each chunk is a row in ``picard_chunks``.

Requires: pip install asyncpg
Environment: NEON_DATABASE_URL (postgres://user:pass@host/db?sslmode=require)
"""

from __future__ import annotations

import json
import os
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "neon"
_API_DOCS_URL  = "https://neon.tech/docs/introduction"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "basic"


class NeonAdapter(Adapter):
    """Scatter chunks into a Neon serverless Postgres database."""

    def __init__(
        self,
        database_url: str | None = None,
        *,
        max_chunk_bytes: int = 500_000_000,
    ) -> None:
        self._dsn = database_url or os.environ.get("NEON_DATABASE_URL", "")
        self._max = max_chunk_bytes
        self._pool = None

    async def _get_pool(self):
        if self._pool is not None:
            return self._pool
        import asyncpg

        self._pool = await asyncpg.create_pool(self._dsn, min_size=1, max_size=5)
        async with self._pool.acquire() as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS picard_chunks (
                    manifest_id TEXT NOT NULL,
                    block_index INT NOT NULL,
                    chunk_index INT NOT NULL,
                    data TEXT NOT NULL,
                    PRIMARY KEY (manifest_id, block_index, chunk_index)
                )
                """
            )
        return self._pool

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=3_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        pool = await self._get_pool()
        chunk = Chunk.decode(encoded_chunk)
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO picard_chunks (manifest_id, block_index, chunk_index, data)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (manifest_id, block_index, chunk_index)
                DO UPDATE SET data = EXCLUDED.data
                """,
                chunk.manifest_id,
                chunk.block_index,
                chunk.chunk_index,
                encoded_chunk,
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
        pool = await self._get_pool()
        loc = json.loads(ref.location)
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT data FROM picard_chunks WHERE manifest_id=$1 AND block_index=$2 AND chunk_index=$3",
                loc["manifest_id"],
                loc["block_index"],
                loc["chunk_index"],
            )
        if row is None:
            raise ValueError(f"chunk not found: {ref.location}")
        return row["data"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        pool = await self._get_pool()
        loc = json.loads(ref.location)
        async with pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM picard_chunks WHERE manifest_id=$1 AND block_index=$2 AND chunk_index=$3",
                loc["manifest_id"],
                loc["block_index"],
                loc["chunk_index"],
            )
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT manifest_id, block_index, chunk_index FROM picard_chunks WHERE manifest_id=$1",
                manifest_id,
            )
        return [
            StoredChunkRef(
                adapter_name=_ADAPTER_NAME,
                location=json.dumps(
                    {
                        "manifest_id": r["manifest_id"],
                        "block_index": r["block_index"],
                        "chunk_index": r["chunk_index"],
                    }
                ),
            )
            for r in rows
        ]

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def health_check(self) -> bool:
        try:
            pool = await self._get_pool()
            async with pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            return True
        except Exception:
            return False
