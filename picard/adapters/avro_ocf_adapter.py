"""Avro OCF adapter -- stores chunks as Avro Object Container Files.

Distinct from avro-schema-registry (which uses Confluent Schema Registry).
This adapter writes local .avro OCF files using fastavro.

Requires: pip install fastavro
"""

from __future__ import annotations

import hashlib
import io
import os
import pathlib
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "avro-ocf"
_API_DOCS_URL  = "https://avro.apache.org/docs/current/specification/"
_API_VERSION   = "1.11"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:8b8b8644ced8fc0e"
_AUTH_TYPE     = "none"

_SCHEMA = {
    "type": "record",
    "name": "PicardChunk",
    "fields": [
        {"name": "token", "type": "string"},
        {"name": "chunk", "type": "string"},
        {"name": "manifest_id", "type": "string"},
    ],
}


class AvroOCFAdapter(Adapter):
    """Scatter chunks inside Avro OCF files stored locally."""

    def __init__(self, *, storage_dir: str = "", max_chunk_bytes: int = 65536) -> None:
        self._dir = pathlib.Path(
            storage_dir or os.path.join(os.path.expanduser("~"), ".picard", "avro_ocf")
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
            tags={"requires": "fastavro", "substrate": "avro-ocf"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import fastavro
        except ImportError:
            raise ImportError("fastavro required: pip install fastavro")
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        self._ensure_dir()
        token = hashlib.sha256(payload).hexdigest()[:24]
        manifest_id = encoded_chunk.split(":")[2] if encoded_chunk.startswith("PCHK:") else token
        record = {"token": token, "chunk": encoded_chunk, "manifest_id": manifest_id}
        buf = io.BytesIO()
        parsed_schema = fastavro.parse_schema(_SCHEMA)
        fastavro.writer(buf, parsed_schema, [record])
        path = self._dir / f"{token}.avro"
        path.write_bytes(buf.getvalue())
        return StoredChunkRef(adapter_name=_NAME, location=str(path))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        try:
            import fastavro
        except ImportError:
            raise ImportError("fastavro required")
        path = pathlib.Path(ref.location)
        if not path.exists():
            raise KeyError(f"not found: {ref.location}")
        with open(path, "rb") as f:
            records = list(fastavro.reader(f))
        if not records:
            raise KeyError("empty avro file")
        return records[0]["chunk"]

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
            import fastavro
        except ImportError:
            return []
        refs = []
        for p in self._dir.glob("*.avro"):
            try:
                with open(p, "rb") as f:
                    records = list(fastavro.reader(f))
                if records:
                    chunk_str = records[0]["chunk"]
                    mid = chunk_str.split(":")[2] if chunk_str.startswith("PCHK:") else ""
                    if mid == manifest_id:
                        refs.append(StoredChunkRef(adapter_name=_NAME, location=str(p)))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            import fastavro
            self._ensure_dir()
            return self._dir.is_dir()
        except Exception:
            return False
