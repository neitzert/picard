"""LanceDB adapter -- stores chunks in a local LanceDB table.

Each chunk is a row; the PCHK string is stored in the ``data`` column.
A dummy vector column satisfies LanceDB's vector requirement.

Requires: pip install lancedb pyarrow
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "lancedb"
_VECTOR_DIM    = 4  # minimal dummy vector
_API_DOCS_URL  = "https://lancedb.github.io/lancedb/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:2fcdb7857b83d76a"
_AUTH_TYPE     = "none"


class LanceDBAdapter(Adapter):
    """Scatter chunks into a local LanceDB store."""

    def __init__(
        self,
        path: str = "~/.picard/lancedb",
        *,
        max_chunk_bytes: int = 500_000_000,
    ) -> None:
        self._path = str(Path(path).expanduser())
        self._max = max_chunk_bytes
        self._db = None

    def _ensure_db(self):
        if self._db is not None:
            return self._db
        import lancedb

        Path(self._path).mkdir(parents=True, exist_ok=True)
        self._db = lancedb.connect(self._path)
        return self._db

    def _table(self, manifest_id: str):
        import pyarrow as pa

        db = self._ensure_db()
        tname = f"picard_{manifest_id}".replace("-", "_")
        try:
            return db.open_table(tname)
        except Exception:
            schema = pa.schema(
                [
                    pa.field("chunk_id", pa.string()),
                    pa.field("data", pa.string()),
                    pa.field("block_index", pa.int32()),
                    pa.field("chunk_index", pa.int32()),
                    pa.field("vector", pa.list_(pa.float32(), _VECTOR_DIM)),
                ]
            )
            return db.create_table(tname, schema=schema)

    @staticmethod
    def _chunk_id(manifest_id: str, block_index: int, chunk_index: int) -> str:
        return f"{manifest_id}:b{block_index}:c{chunk_index}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=50_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import pyarrow as pa

        chunk = Chunk.decode(encoded_chunk)
        table = self._table(chunk.manifest_id)
        chunk_id = self._chunk_id(chunk.manifest_id, chunk.block_index, chunk.chunk_index)
        # delete old version if exists
        try:
            table.delete(f"chunk_id = '{chunk_id}'")
        except Exception:
            pass
        table.add(
            pa.table(
                {
                    "chunk_id": [chunk_id],
                    "data": [encoded_chunk],
                    "block_index": [chunk.block_index],
                    "chunk_index": [chunk.chunk_index],
                    "vector": [[0.0] * _VECTOR_DIM],
                }
            )
        )
        loc = json.dumps({"manifest_id": chunk.manifest_id, "chunk_id": chunk_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        table = self._table(loc["manifest_id"])
        result = table.search().where(f"chunk_id = '{loc['chunk_id']}'").limit(1).to_list()
        if not result:
            raise ValueError(f"chunk not found: {ref.location}")
        return result[0]["data"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        table = self._table(loc["manifest_id"])
        table.delete(f"chunk_id = '{loc['chunk_id']}'")
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        table = self._table(manifest_id)
        rows = table.search().select(["chunk_id"]).to_list()
        return [
            StoredChunkRef(
                adapter_name=_ADAPTER_NAME,
                location=json.dumps({"manifest_id": manifest_id, "chunk_id": r["chunk_id"]}),
            )
            for r in rows
        ]

    async def close(self) -> None:
        self._db = None

    async def health_check(self) -> bool:
        try:
            self._ensure_db()
            return True
        except Exception:
            return False
