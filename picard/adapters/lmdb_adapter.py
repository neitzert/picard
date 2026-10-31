"""LMDB adapter -- stores chunks in a Lightning Memory-Mapped Database.

Requires: pip install lmdb  (Linux/macOS only)
"""

from __future__ import annotations

import sys
from typing import Sequence

if sys.platform == "win32":
    raise ImportError("lmdb_adapter requires Linux or macOS")

from pathlib import Path

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "lmdb"
_DEFAULT_MAP_SIZE = 10 * 1024 ** 3


class LMDBAdapter(Adapter):
    """Scatter chunks into an LMDB environment."""

    def __init__(
        self,
        path: str = "~/.picard/lmdb/picard",
        *,
        map_size: int = _DEFAULT_MAP_SIZE,
        max_chunk_bytes: int = 500_000_000,
    ) -> None:
        self._path = str(Path(path).expanduser())
        self._map_size = map_size
        self._max = max_chunk_bytes
        self._env = None

    def _ensure_env(self):
        if self._env is not None:
            return self._env
        import lmdb

        Path(self._path).mkdir(parents=True, exist_ok=True)
        self._env = lmdb.open(self._path, map_size=self._map_size, max_dbs=0)
        return self._env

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
            rate_limit_per_min=500_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        env = self._ensure_env()
        chunk = Chunk.decode(encoded_chunk)
        key = self._key(chunk.manifest_id, chunk.block_index, chunk.chunk_index)
        with env.begin(write=True) as txn:
            txn.put(key, encoded_chunk.encode())
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=key.decode())

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        env = self._ensure_env()
        with env.begin() as txn:
            value = txn.get(ref.location.encode())
        if value is None:
            raise ValueError(f"chunk not found: {ref.location}")
        return value.decode()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        env = self._ensure_env()
        with env.begin(write=True) as txn:
            return txn.delete(ref.location.encode())

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        env = self._ensure_env()
        prefix = self._prefix(manifest_id)
        refs: list[StoredChunkRef] = []
        with env.begin() as txn:
            cursor = txn.cursor()
            if cursor.set_range(prefix):
                while cursor.key().startswith(prefix):
                    refs.append(
                        StoredChunkRef(
                            adapter_name=_ADAPTER_NAME,
                            location=cursor.key().decode(),
                        )
                    )
                    if not cursor.next():
                        break
        return refs

    async def close(self) -> None:
        if self._env is not None:
            self._env.close()
            self._env = None

    async def health_check(self) -> bool:
        try:
            self._ensure_env()
            return True
        except Exception:
            return False
