"""TimescaleDB hypertable adapter -- stores chunks as time-series rows.

Uses asyncpg to write chunks to a TimescaleDB hypertable. The table is created
on first write if it doesn't exist. TimescaleDB is a PostgreSQL extension, so
any PostgreSQL connection string works.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "timescaledb-row"
_TABLE = "picard_chunks_ts"
_API_DOCS_URL  = "https://docs.timescale.com/api/latest/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a4d2b62d7a005bea"
_AUTH_TYPE     = "none"
_DDL = f"""
CREATE TABLE IF NOT EXISTS {_TABLE} (
    time        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    token       TEXT NOT NULL,
    chunk       TEXT NOT NULL,
    manifest_id TEXT NOT NULL
);
SELECT create_hypertable('{_TABLE}', 'time', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS idx_{_TABLE}_token ON {_TABLE} (token);
CREATE INDEX IF NOT EXISTS idx_{_TABLE}_manifest ON {_TABLE} (manifest_id);
"""


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class TimescaledbRowAdapter(Adapter):

    def __init__(self, *, connection_string: str = "") -> None:
        self._dsn = connection_string
        self._pool = None

    async def _get_pool(self):
        if self._pool is None:
            import asyncpg
            self._pool = await asyncpg.create_pool(self._dsn)
            async with self._pool.acquire() as conn:
                # TimescaleDB DDL -- split on semicolons for compatibility
                for stmt in _DDL.strip().split(";"):
                    stmt = stmt.strip()
                    if stmt:
                        try:
                            await conn.execute(stmt)
                        except Exception:
                            pass
        return self._pool

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "timescaledb-hypertable", "timeseries": "postgres"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        pool = await self._get_pool()
        token = uuid.uuid4().hex
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        async with pool.acquire() as conn:
            await conn.execute(
                f"INSERT INTO {_TABLE} (token, chunk, manifest_id) VALUES ($1, $2, $3)",
                token, encoded_chunk, manifest_id,
            )
        loc = json.dumps({"token": token})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        pool = await self._get_pool()
        loc = json.loads(ref.location)
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                f"SELECT chunk FROM {_TABLE} WHERE token = $1 ORDER BY time DESC LIMIT 1",
                loc["token"],
            )
        if row is None:
            raise KeyError(f"chunk {loc['token']} not found")
        return row["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        pool = await self._get_pool()
        loc = json.loads(ref.location)
        async with pool.acquire() as conn:
            result = await conn.execute(
                f"DELETE FROM {_TABLE} WHERE token = $1", loc["token"]
            )
        return result != "DELETE 0"

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                f"SELECT DISTINCT token FROM {_TABLE} WHERE manifest_id = $1",
                manifest_id,
            )
        return [
            StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": row["token"]}))
            for row in rows
        ]

    async def close(self) -> None:
        if self._pool:
            await self._pool.close()
            self._pool = None

    async def health_check(self) -> bool:
        if not self._dsn:
            return False
        try:
            pool = await self._get_pool()
            async with pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            return True
        except Exception:
            return False
