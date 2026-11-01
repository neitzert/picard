"""BSON document adapter -- stores chunks as BSON-encoded files.

Encodes each chunk as a BSON document with token, chunk, and manifest_id fields.
Uses the bson package from pymongo.

Requires: pip install pymongo  (provides the bson module)
"""

from __future__ import annotations

import hashlib
import os
import pathlib
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "bson-doc"
_API_DOCS_URL  = "https://bsonspec.org/spec.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:5555ba66bb07f8ec"
_AUTH_TYPE     = "none"


class BSONDocAdapter(Adapter):
    """Scatter chunks inside BSON document files stored locally."""

    def __init__(self, *, storage_dir: str = "", max_chunk_bytes: int = 65536) -> None:
        self._dir = pathlib.Path(
            storage_dir or os.path.join(os.path.expanduser("~"), ".picard", "bson")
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
            tags={"requires": "pymongo", "substrate": "bson-document"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import bson
        except ImportError:
            raise ImportError("pymongo required: pip install pymongo")
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        self._ensure_dir()
        token = hashlib.sha256(payload).hexdigest()[:24]
        manifest_id = encoded_chunk.split(":")[2] if encoded_chunk.startswith("PCHK:") else token
        doc = {"token": token, "chunk": encoded_chunk, "manifest_id": manifest_id}
        raw = bson.encode(doc)
        path = self._dir / f"{token}.bson"
        path.write_bytes(raw)
        return StoredChunkRef(adapter_name=_NAME, location=str(path))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        try:
            import bson
        except ImportError:
            raise ImportError("pymongo required")
        path = pathlib.Path(ref.location)
        if not path.exists():
            raise KeyError(f"not found: {ref.location}")
        doc = bson.decode(path.read_bytes())
        return doc["chunk"]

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
            import bson
        except ImportError:
            return []
        refs = []
        for p in self._dir.glob("*.bson"):
            try:
                doc = bson.decode(p.read_bytes())
                chunk_str = doc["chunk"]
                mid = chunk_str.split(":")[2] if chunk_str.startswith("PCHK:") else ""
                if mid == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=str(p)))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            import bson
            self._ensure_dir()
            return self._dir.is_dir()
        except Exception:
            return False
