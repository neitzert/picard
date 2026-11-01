"""MessagePack ext adapter -- stores chunks as msgpack ext type 127.

Encodes each chunk using MessagePack ext type 127 (application-defined).
Stores files locally.

Requires: pip install picard-store[msgpack]  (msgpack)
"""

from __future__ import annotations

import os
import pathlib
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "msgpack-ext"
_API_DOCS_URL  = "https://msgpack.org/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"
_EXT_TYPE = 127


class MsgpackExtAdapter(Adapter):
    """Scatter chunks inside MessagePack ext-type-127 containers stored locally."""

    def __init__(
        self,
        *,
        storage_dir: str = "",
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._dir = pathlib.Path(storage_dir or os.path.join(os.getcwd(), ".picard_msgpack"))
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            tags={
                "requires": "msgpack",
                "substrate": "msgpack-ext-127",
            },
        )

    def _ensure_dir(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import msgpack
        except ImportError:
            raise ImportError("msgpack required: pip install msgpack")
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        self._ensure_dir()
        import hashlib
        chunk_id = hashlib.sha256(payload).hexdigest()[:24]
        ext_data = msgpack.packb(msgpack.ExtType(_EXT_TYPE, payload))
        path = self._dir / f"{chunk_id}.msgpack"
        path.write_bytes(ext_data)
        return StoredChunkRef(adapter_name=_NAME, location=str(path))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        try:
            import msgpack
        except ImportError:
            raise ImportError("msgpack required")
        path = pathlib.Path(ref.location)
        if not path.exists():
            raise KeyError(f"file not found: {ref.location}")
        ext_data = path.read_bytes()
        value = msgpack.unpackb(ext_data)
        if isinstance(value, msgpack.ExtType):
            return value.data.decode("utf-8")
        if isinstance(value, bytes):
            return value.decode("utf-8")
        return str(value)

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
            import msgpack
        except ImportError:
            return []
        from picard.chunker import Chunk
        refs = []
        for mp_file in self._dir.glob("*.msgpack"):
            try:
                ext_data = mp_file.read_bytes()
                value = msgpack.unpackb(ext_data)
                if isinstance(value, msgpack.ExtType):
                    chunk_str = value.data.decode("utf-8")
                else:
                    chunk_str = value.decode("utf-8") if isinstance(value, bytes) else str(value)
                if Chunk.decode(chunk_str).manifest_id == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=str(mp_file)))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            import msgpack
            self._ensure_dir()
            return self._dir.is_dir()
        except Exception:
            return False
