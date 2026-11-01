"""Milvus adapter -- stores chunks in a Milvus collection.

Each chunk is an entity with a deterministic int64 primary key derived from
the chunk coordinates.  A dummy float32 vector satisfies Milvus's vector
field requirement.

Requires: pip install pymilvus>=2.4
Environment: MILVUS_HOST (default localhost), MILVUS_PORT (default 19530)
"""

from __future__ import annotations

import hashlib
import json
import os
import struct
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "milvus"
_API_DOCS_URL  = "https://milvus.io/docs"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:af6ec094f2b726cf"
_AUTH_TYPE     = "none"
_VECTOR_DIM = 4
_COLLECTION = "picard_chunks"


def _chunk_pk(manifest_id: str, block_index: int, chunk_index: int) -> int:
    seed = f"picard:{manifest_id}:{block_index}:{chunk_index}"
    raw = hashlib.sha256(seed.encode()).digest()[:8]
    val = struct.unpack(">Q", raw)[0]
    return val & 0x7FFF_FFFF_FFFF_FFFF  # positive int64


class MilvusAdapter(Adapter):
    """Scatter chunks into Milvus."""

    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        *,
        max_chunk_bytes: int = 65_536,
    ) -> None:
        self._host = host or os.environ.get("MILVUS_HOST", "localhost")
        self._port = port or int(os.environ.get("MILVUS_PORT", "19530"))
        self._max = max_chunk_bytes
        self._connected = False

    def _ensure_collection(self):
        from pymilvus import (
            Collection,
            CollectionSchema,
            DataType,
            FieldSchema,
            connections,
            utility,
        )

        if not self._connected:
            connections.connect(host=self._host, port=self._port)
            self._connected = True

        if not utility.has_collection(_COLLECTION):
            fields = [
                FieldSchema(name="pk", dtype=DataType.INT64, is_primary=True),
                FieldSchema(name="manifest_id", dtype=DataType.VARCHAR, max_length=256),
                FieldSchema(name="block_index", dtype=DataType.INT32),
                FieldSchema(name="chunk_index", dtype=DataType.INT32),
                FieldSchema(name="data", dtype=DataType.VARCHAR, max_length=self._max),
                FieldSchema(
                    name="vec",
                    dtype=DataType.FLOAT_VECTOR,
                    dim=_VECTOR_DIM,
                ),
            ]
            schema = CollectionSchema(fields)
            col = Collection(name=_COLLECTION, schema=schema)
            col.create_index(
                field_name="vec",
                index_params={"index_type": "FLAT", "metric_type": "L2", "params": {}},
            )
        col = Collection(_COLLECTION)
        col.load()
        return col

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        col = self._ensure_collection()
        chunk = Chunk.decode(encoded_chunk)
        pk = _chunk_pk(chunk.manifest_id, chunk.block_index, chunk.chunk_index)
        # delete old if exists
        try:
            col.delete(f"pk == {pk}")
        except Exception:
            pass
        col.insert(
            [
                [pk],
                [chunk.manifest_id],
                [chunk.block_index],
                [chunk.chunk_index],
                [encoded_chunk],
                [[0.0] * _VECTOR_DIM],
            ]
        )
        col.flush()
        loc = json.dumps({"manifest_id": chunk.manifest_id, "pk": pk})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        col = self._ensure_collection()
        loc = json.loads(ref.location)
        result = col.query(expr=f"pk == {loc['pk']}", output_fields=["data"])
        if not result:
            raise ValueError(f"chunk not found: {ref.location}")
        return result[0]["data"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        col = self._ensure_collection()
        loc = json.loads(ref.location)
        col.delete(f"pk == {loc['pk']}")
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        col = self._ensure_collection()
        safe_id = manifest_id.replace("'", "\\'")
        result = col.query(
            expr=f"manifest_id == '{safe_id}'",
            output_fields=["pk", "manifest_id"],
            limit=10_000,
        )
        return [
            StoredChunkRef(
                adapter_name=_ADAPTER_NAME,
                location=json.dumps({"manifest_id": manifest_id, "pk": r["pk"]}),
            )
            for r in result
        ]

    async def close(self) -> None:
        if self._connected:
            from pymilvus import connections

            connections.disconnect("default")
            self._connected = False

    async def health_check(self) -> bool:
        try:
            from pymilvus import connections, utility

            if not self._connected:
                connections.connect(host=self._host, port=self._port)
                self._connected = True
            return utility.get_server_version() != ""
        except Exception:
            return False
