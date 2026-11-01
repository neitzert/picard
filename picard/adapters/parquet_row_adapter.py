"""Apache Parquet adapter -- stores chunks as single-row Parquet files.

Requires: pip install pyarrow
"""

from __future__ import annotations

import hashlib
import os
import pathlib
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "parquet-row"
_API_DOCS_URL  = "https://parquet.apache.org/docs/file-format/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:4e8a6a7b810e974e"
_AUTH_TYPE     = "none"


class ParquetRowAdapter(Adapter):
    """Scatter chunks inside Apache Parquet files stored locally."""

    def __init__(self, *, storage_dir: str = "", max_chunk_bytes: int = 65536) -> None:
        self._dir = pathlib.Path(
            storage_dir or os.path.join(os.path.expanduser("~"), ".picard", "parquet")
        )
        self._max = max_chunk_bytes

    def _ensure_dir(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            tags={"requires": "pyarrow", "substrate": "apache-parquet"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import pyarrow as pa
            import pyarrow.parquet as pq
        except ImportError:
            raise ImportError("pyarrow required: pip install pyarrow")
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        self._ensure_dir()
        token = hashlib.sha256(payload).hexdigest()[:24]
        manifest_id = encoded_chunk.split(":")[2] if encoded_chunk.startswith("PCHK:") else token
        table = pa.table({
            "token": [token],
            "chunk": [encoded_chunk],
            "manifest_id": [manifest_id],
        })
        path = self._dir / f"{token}.parquet"
        pq.write_table(table, str(path))
        return StoredChunkRef(adapter_name=_NAME, location=str(path))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        try:
            import pyarrow.parquet as pq
        except ImportError:
            raise ImportError("pyarrow required")
        path = pathlib.Path(ref.location)
        if not path.exists():
            raise KeyError(f"not found: {ref.location}")
        table = pq.read_table(str(path), columns=["chunk"])
        return table["chunk"][0].as_py()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = pathlib.Path(ref.location)
        if path.exists():
            path.unlink()
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not self._dir.exists():
            return []
        try:
            import pyarrow.parquet as pq
        except ImportError:
            return []
        from picard.chunker import Chunk
        refs = []
        for p in self._dir.glob("*.parquet"):
            try:
                table = pq.read_table(str(p), columns=["chunk", "manifest_id"])
                mid = table["manifest_id"][0].as_py()
                if mid == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=str(p)))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            import pyarrow.parquet
            self._ensure_dir()
            return self._dir.is_dir()
        except Exception:
            return False
