"""DuckDB adapter -- stores chunks as rows in a local DuckDB database.

Requires: pip install duckdb
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "duckdb"


class DuckDBAdapter(Adapter):
    """Scatter chunks into a local DuckDB database."""

    def __init__(
        self,
        path: str = "~/.picard/duckdb/picard.duckdb",
        *,
        max_chunk_bytes: int = 500_000_000,
    ) -> None:
        self._path = str(Path(path).expanduser())
        self._max = max_chunk_bytes
        self._con = None

    def _ensure_con(self):
        if self._con is not None:
            return self._con
        import duckdb

        Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._con = duckdb.connect(self._path)
        self._con.execute(
            """
            CREATE TABLE IF NOT EXISTS picard_chunks (
                manifest_id TEXT NOT NULL,
                block_index  INTEGER NOT NULL,
                chunk_index  INTEGER NOT NULL,
                data         TEXT NOT NULL,
                PRIMARY KEY (manifest_id, block_index, chunk_index)
            )
            """
        )
        return self._con

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=100_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        con = self._ensure_con()
        chunk = Chunk.decode(encoded_chunk)
        con.execute(
            "INSERT OR REPLACE INTO picard_chunks VALUES (?, ?, ?, ?)",
            [chunk.manifest_id, chunk.block_index, chunk.chunk_index, encoded_chunk],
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
        con = self._ensure_con()
        loc = json.loads(ref.location)
        row = con.execute(
            "SELECT data FROM picard_chunks WHERE manifest_id=? AND block_index=? AND chunk_index=?",
            [loc["manifest_id"], loc["block_index"], loc["chunk_index"]],
        ).fetchone()
        if row is None:
            raise ValueError(f"chunk not found: {ref.location}")
        return row[0]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        con = self._ensure_con()
        loc = json.loads(ref.location)
        con.execute(
            "DELETE FROM picard_chunks WHERE manifest_id=? AND block_index=? AND chunk_index=?",
            [loc["manifest_id"], loc["block_index"], loc["chunk_index"]],
        )
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        con = self._ensure_con()
        rows = con.execute(
            "SELECT manifest_id, block_index, chunk_index FROM picard_chunks WHERE manifest_id=?",
            [manifest_id],
        ).fetchall()
        return [
            StoredChunkRef(
                adapter_name=_ADAPTER_NAME,
                location=json.dumps(
                    {
                        "manifest_id": r[0],
                        "block_index": r[1],
                        "chunk_index": r[2],
                    }
                ),
            )
            for r in rows
        ]

    async def close(self) -> None:
        if self._con is not None:
            self._con.close()
            self._con = None

    async def health_check(self) -> bool:
        try:
            con = self._ensure_con()
            con.execute("SELECT 1").fetchone()
            return True
        except Exception:
            return False
