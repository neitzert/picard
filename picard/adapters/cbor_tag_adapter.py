"""CBOR tag adapter -- stores chunks wrapped in CBOR application tag 65535.

Encodes each chunk as CBOR using application-specific tag 65535.  Stores
files locally.  The tag is in the unassigned / private-use range.

Requires: pip install picard-store[cbor]  (cbor2)
"""

from __future__ import annotations

import os
import pathlib
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "cbor-tag"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc8949"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"
_TAG_NUMBER = 65535


class CBORTagAdapter(Adapter):
    """Scatter chunks inside CBOR tag 65535 containers stored locally."""

    def __init__(
        self,
        *,
        storage_dir: str = "",
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._dir = pathlib.Path(storage_dir or os.path.join(os.getcwd(), ".picard_cbor"))
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            tags={
                "requires": "cbor2",
                "substrate": "cbor-tag-65535",
            },
        )

    def _ensure_dir(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import cbor2
        except ImportError:
            raise ImportError("cbor2 required: pip install cbor2")
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        self._ensure_dir()
        import hashlib
        chunk_id = hashlib.sha256(payload).hexdigest()[:24]
        tagged = cbor2.CBORTag(_TAG_NUMBER, encoded_chunk)
        cbor_data = cbor2.dumps(tagged)
        path = self._dir / f"{chunk_id}.cbor"
        path.write_bytes(cbor_data)
        return StoredChunkRef(adapter_name=_NAME, location=str(path))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        try:
            import cbor2
        except ImportError:
            raise ImportError("cbor2 required")
        path = pathlib.Path(ref.location)
        if not path.exists():
            raise KeyError(f"file not found: {ref.location}")
        cbor_data = path.read_bytes()
        tagged = cbor2.loads(cbor_data)
        if isinstance(tagged, cbor2.CBORTag):
            value = tagged.value
        else:
            value = tagged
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
            import cbor2
        except ImportError:
            return []
        from picard.chunker import Chunk
        refs = []
        for cbor_file in self._dir.glob("*.cbor"):
            try:
                cbor_data = cbor_file.read_bytes()
                tagged = cbor2.loads(cbor_data)
                if isinstance(tagged, cbor2.CBORTag):
                    value = tagged.value
                else:
                    value = tagged
                chunk_str = value if isinstance(value, str) else value.decode("utf-8")
                if Chunk.decode(chunk_str).manifest_id == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=str(cbor_file)))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            import cbor2
            self._ensure_dir()
            return self._dir.is_dir()
        except Exception:
            return False
