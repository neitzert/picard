"""Apache ORC adapter -- stores chunks as single-row ORC files.

Requires: pip install pyorc
"""

from __future__ import annotations

import hashlib
import io
import os
import pathlib
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "orc-row"
_API_DOCS_URL  = "https://orc.apache.org/specification/ORCv1/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:7eb96702a70ff516"
_AUTH_TYPE     = "none"


class ORCRowAdapter(Adapter):
    """Scatter chunks inside Apache ORC files stored locally."""

    def __init__(self, *, storage_dir: str = "", max_chunk_bytes: int = 65536) -> None:
        self._dir = pathlib.Path(
            storage_dir or os.path.join(os.path.expanduser("~"), ".picard", "orc")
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
            tags={"requires": "pyorc", "substrate": "apache-orc"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import pyorc
        except ImportError:
            raise ImportError("pyorc required: pip install pyorc")
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        self._ensure_dir()
        token = hashlib.sha256(payload).hexdigest()[:24]
        manifest_id = encoded_chunk.split(":")[2] if encoded_chunk.startswith("PCHK:") else token
        path = self._dir / f"{token}.orc"
        with open(path, "wb") as f:
            with pyorc.Writer(
                f,
                "struct<token:string,chunk:string,manifest_id:string>",
            ) as writer:
                writer.write((token, encoded_chunk, manifest_id))
        return StoredChunkRef(adapter_name=_NAME, location=str(path))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        try:
            import pyorc
        except ImportError:
            raise ImportError("pyorc required")
        path = pathlib.Path(ref.location)
        if not path.exists():
            raise KeyError(f"not found: {ref.location}")
        with open(path, "rb") as f:
            reader = pyorc.Reader(f)
            row = next(iter(reader))
        return row[1]  # chunk field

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
            import pyorc
        except ImportError:
            return []
        refs = []
        for p in self._dir.glob("*.orc"):
            try:
                with open(p, "rb") as f:
                    reader = pyorc.Reader(f)
                    row = next(iter(reader))
                chunk_str = row[1]
                mid = chunk_str.split(":")[2] if chunk_str.startswith("PCHK:") else ""
                if mid == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=str(p)))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            import pyorc
            self._ensure_dir()
            return self._dir.is_dir()
        except Exception:
            return False
