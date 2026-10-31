"""RocksDB adapter -- stores chunks in a local RocksDB database.

Requires: pip install rocksdb3  (Linux/macOS only)
"""

from __future__ import annotations

import sys
from typing import Sequence

if sys.platform == "win32":
    raise ImportError("rocksdb_adapter requires Linux or macOS")

from pathlib import Path

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "rocksdb"


class RocksDBAdapter(Adapter):
    """Scatter chunks into a RocksDB store."""

    def __init__(
        self,
        path: str = "~/.picard/rocksdb/picard",
        *,
        max_chunk_bytes: int = 500_000_000,
    ) -> None:
        self._path = str(Path(path).expanduser())
        self._max = max_chunk_bytes
        self._db = None

    def _ensure_db(self):
        if self._db is not None:
            return self._db
        import rocksdb3

        Path(self._path).mkdir(parents=True, exist_ok=True)
        opts = rocksdb3.Options()
        opts.create_if_missing = True
        self._db = rocksdb3.open_default(self._path, opts)
        return self._db

    @staticmethod
    def _key(manifest_id: str, block_index: int, chunk_index: int) -> bytes:
        return f"{manifest_id}:{block_index}:{chunk_index}".encode()

    @staticmethod
    def _prefix(manifest_id: str) -> bytes:
        return f"{manifest_id}:".encode()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=1_000_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        db = self._ensure_db()
        chunk = Chunk.decode(encoded_chunk)
        key = self._key(chunk.manifest_id, chunk.block_index, chunk.chunk_index)
        db.put(key, encoded_chunk.encode())
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=key.decode())

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        db = self._ensure_db()
        value = db.get(ref.location.encode())
        if value is None:
            raise ValueError(f"chunk not found: {ref.location}")
        return value.decode()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        db = self._ensure_db()
        db.delete(ref.location.encode())
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        db = self._ensure_db()
        prefix = self._prefix(manifest_id)
        refs: list[StoredChunkRef] = []
        it = db.iterator()
        it.seek(prefix)
        while it.valid():
            key = it.key()
            if not key.startswith(prefix):
                break
            refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=key.decode()))
            it.next()
        return refs

    async def close(self) -> None:
        if self._db is not None:
            self._db = None

    async def health_check(self) -> bool:
        try:
            self._ensure_db()
            return True
        except Exception:
            return False
