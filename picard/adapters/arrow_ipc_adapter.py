"""Apache Arrow IPC adapter -- stores chunks as Arrow IPC (Feather v2) files.

Distinct from parquet-row: uses Arrow's native IPC format, not Parquet.

Requires: pip install pyarrow
"""

from __future__ import annotations

import hashlib
import os
import pathlib
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "arrow-ipc"
_API_DOCS_URL  = "https://arrow.apache.org/docs/format/IPC.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:09d0e844a42341f0"
_AUTH_TYPE     = "none"


class ArrowIPCAdapter(Adapter):
    """Scatter chunks inside Apache Arrow IPC files stored locally."""

    def __init__(self, *, storage_dir: str = "", max_chunk_bytes: int = 65536) -> None:
        self._dir = pathlib.Path(
            storage_dir or os.path.join(os.path.expanduser("~"), ".picard", "arrow_ipc")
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
            tags={"requires": "pyarrow", "substrate": "apache-arrow-ipc"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import pyarrow as pa
        except ImportError:
            raise ImportError("pyarrow required: pip install pyarrow")
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        self._ensure_dir()
        token = hashlib.sha256(payload).hexdigest()[:24]
        manifest_id = encoded_chunk.split(":")[2] if encoded_chunk.startswith("PCHK:") else token
        schema = pa.schema([
            pa.field("token", pa.string()),
            pa.field("chunk", pa.string()),
            pa.field("manifest_id", pa.string()),
        ])
        table = pa.table({
            "token": [token],
            "chunk": [encoded_chunk],
            "manifest_id": [manifest_id],
        }, schema=schema)
        path = self._dir / f"{token}.arrow"
        with pa.ipc.new_file(str(path), schema) as writer:
            writer.write_table(table)
        return StoredChunkRef(adapter_name=_NAME, location=str(path))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        try:
            import pyarrow as pa
        except ImportError:
            raise ImportError("pyarrow required")
        path = pathlib.Path(ref.location)
        if not path.exists():
            raise KeyError(f"not found: {ref.location}")
        with pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()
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
            import pyarrow as pa
        except ImportError:
            return []
        from picard.chunker import Chunk
        refs = []
        for p in self._dir.glob("*.arrow"):
            try:
                with pa.ipc.open_file(str(p)) as reader:
                    table = reader.read_all()
                mid = table["manifest_id"][0].as_py()
                if mid == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=str(p)))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            import pyarrow
            self._ensure_dir()
            return self._dir.is_dir()
        except Exception:
            return False
