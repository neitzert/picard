"""Weaviate adapter -- stores chunks as objects in a Weaviate collection.

Each chunk is stored as an object with a ``data`` property containing the
PCHK-encoded string.  A deterministic UUID is derived from the chunk coordinates.

Requires: pip install weaviate-client>=4
Environment: WEAVIATE_URL (default http://localhost:8080)
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "weaviate"
_API_DOCS_URL  = 'https://weaviate.io/developers/weaviate/api/rest'
_API_VERSION   = 'v1'
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = 'bearer'


def _chunk_uuid(manifest_id: str, block_index: int, chunk_index: int) -> str:
    seed = f"picard:{manifest_id}:{block_index}:{chunk_index}"
    h = hashlib.sha256(seed.encode()).digest()[:16]
    return str(uuid.UUID(bytes=h, version=5))


class WeaviateAdapter(Adapter):
    """Scatter chunks into a Weaviate vector database."""

    def __init__(
        self,
        url: str | None = None,
        *,
        collection: str = "PicardChunk",
        max_chunk_bytes: int = 500_000_000,
    ) -> None:
        self._url = url or os.environ.get("WEAVIATE_URL", "http://localhost:8080")
        self._collection_name = collection
        self._max = max_chunk_bytes
        self._client = None

    def _ensure_client(self):
        if self._client is not None:
            return self._client
        import weaviate
        import weaviate.classes as wvc

        self._client = weaviate.connect_to_local(
            host=self._url.replace("http://", "").split(":")[0],
            port=int(self._url.rsplit(":", 1)[-1]) if ":" in self._url.rsplit("/", 1)[-1] else 8080,
        )
        if not self._client.collections.exists(self._collection_name):
            self._client.collections.create(
                self._collection_name,
                properties=[
                    wvc.config.Property(name="manifest_id", data_type=wvc.config.DataType.TEXT),
                    wvc.config.Property(name="block_index", data_type=wvc.config.DataType.INT),
                    wvc.config.Property(name="chunk_index", data_type=wvc.config.DataType.INT),
                    wvc.config.Property(name="data", data_type=wvc.config.DataType.TEXT),
                ],
                vectorizer_config=wvc.config.Configure.Vectorizer.none(),
            )
        return self._client

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        client = self._ensure_client()
        chunk = Chunk.decode(encoded_chunk)
        obj_uuid = _chunk_uuid(chunk.manifest_id, chunk.block_index, chunk.chunk_index)
        col = client.collections.get(self._collection_name)
        col.data.insert(
            properties={
                "manifest_id": chunk.manifest_id,
                "block_index": chunk.block_index,
                "chunk_index": chunk.chunk_index,
                "data": encoded_chunk,
            },
            uuid=obj_uuid,
        )
        loc = json.dumps(
            {
                "manifest_id": chunk.manifest_id,
                "uuid": obj_uuid,
            }
        )
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        client = self._ensure_client()
        loc = json.loads(ref.location)
        col = client.collections.get(self._collection_name)
        obj = col.query.fetch_object_by_id(loc["uuid"])
        if obj is None:
            raise ValueError(f"chunk not found: {ref.location}")
        return obj.properties["data"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        client = self._ensure_client()
        loc = json.loads(ref.location)
        col = client.collections.get(self._collection_name)
        col.data.delete_by_id(loc["uuid"])
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import weaviate.classes.query as wq

        client = self._ensure_client()
        col = client.collections.get(self._collection_name)
        result = col.query.fetch_objects(
            filters=wq.Filter.by_property("manifest_id").equal(manifest_id),
            return_properties=["manifest_id"],
            limit=10_000,
        )
        return [
            StoredChunkRef(
                adapter_name=_ADAPTER_NAME,
                location=json.dumps(
                    {"manifest_id": manifest_id, "uuid": str(obj.uuid)}
                ),
            )
            for obj in result.objects
        ]

    async def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    async def health_check(self) -> bool:
        try:
            client = self._ensure_client()
            return client.is_ready()
        except Exception:
            return False
