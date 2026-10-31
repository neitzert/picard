"""ChromaDB adapter -- stores chunks as documents in a local ChromaDB collection.

Requires: pip install chromadb
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "chromadb"


class ChromaDBAdapter(Adapter):
    """Scatter chunks into a local ChromaDB persistent store."""

    def __init__(
        self,
        path: str = "~/.picard/chromadb",
        *,
        max_chunk_bytes: int = 41_000,
    ) -> None:
        self._path = str(Path(path).expanduser())
        self._max = max_chunk_bytes
        self._client = None

    def _ensure_client(self):
        if self._client is not None:
            return self._client
        import chromadb

        Path(self._path).mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=self._path)
        return self._client

    def _collection(self, manifest_id: str):
        client = self._ensure_client()
        name = f"picard_{manifest_id}".replace("-", "_")
        return client.get_or_create_collection(name)

    @staticmethod
    def _doc_id(block_index: int, chunk_index: int) -> str:
        return f"b{block_index}_c{chunk_index}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk = Chunk.decode(encoded_chunk)
        col = self._collection(chunk.manifest_id)
        doc_id = self._doc_id(chunk.block_index, chunk.chunk_index)
        col.upsert(
            ids=[doc_id],
            documents=[encoded_chunk],
            metadatas=[
                {
                    "manifest_id": chunk.manifest_id,
                    "block_index": chunk.block_index,
                    "chunk_index": chunk.chunk_index,
                }
            ],
        )
        loc = json.dumps({"manifest_id": chunk.manifest_id, "doc_id": doc_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        col = self._collection(loc["manifest_id"])
        result = col.get(ids=[loc["doc_id"]])
        docs = result.get("documents") or []
        if not docs:
            raise ValueError(f"chunk not found: {ref.location}")
        return docs[0]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        col = self._collection(loc["manifest_id"])
        col.delete(ids=[loc["doc_id"]])
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        col = self._collection(manifest_id)
        result = col.get()
        ids = result.get("ids") or []
        return [
            StoredChunkRef(
                adapter_name=_ADAPTER_NAME,
                location=json.dumps({"manifest_id": manifest_id, "doc_id": doc_id}),
            )
            for doc_id in ids
        ]

    async def close(self) -> None:
        self._client = None

    async def health_check(self) -> bool:
        try:
            self._ensure_client()
            return True
        except Exception:
            return False
