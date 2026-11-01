"""Cap'n Proto adapter -- stores chunks as Cap'n Proto message files.

Uses pycapnp with an inline schema string.  No .capnp file compilation needed.

Requires: pip install pycapnp
"""

from __future__ import annotations

import hashlib
import os
import pathlib
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "capnproto"
_API_DOCS_URL  = "https://capnproto.org/encoding.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:54a93e0c0da25edb"
_AUTH_TYPE     = "none"

_SCHEMA_TEXT = """
@0xbf5147cbbecf40c1;
struct PicardChunk {
  token @0 :Text;
  chunk @1 :Text;
  manifestId @2 :Text;
}
"""


class CapnProtoAdapter(Adapter):
    """Scatter chunks inside Cap'n Proto message files stored locally."""

    def __init__(self, *, storage_dir: str = "", max_chunk_bytes: int = 65536) -> None:
        self._dir = pathlib.Path(
            storage_dir or os.path.join(os.path.expanduser("~"), ".picard", "capnproto")
        )
        self._max = max_chunk_bytes
        self._schema = None

    def _ensure_dir(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)

    def _get_schema(self):
        if self._schema is None:
            try:
                import capnp
            except ImportError:
                raise ImportError("pycapnp required: pip install pycapnp")
            self._schema = capnp.parse_schema_string(_SCHEMA_TEXT)
        return self._schema

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            tags={"requires": "pycapnp", "substrate": "capnproto-message"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import capnp
        except ImportError:
            raise ImportError("pycapnp required: pip install pycapnp")
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        self._ensure_dir()
        token = hashlib.sha256(payload).hexdigest()[:24]
        manifest_id = encoded_chunk.split(":")[2] if encoded_chunk.startswith("PCHK:") else token
        schema = self._get_schema()
        PicardChunk = schema.PicardChunk
        msg = PicardChunk.new_message(token=token, chunk=encoded_chunk, manifestId=manifest_id)
        raw = msg.to_bytes()
        path = self._dir / f"{token}.capnp.bin"
        path.write_bytes(raw)
        return StoredChunkRef(adapter_name=_NAME, location=str(path))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        try:
            import capnp
        except ImportError:
            raise ImportError("pycapnp required")
        path = pathlib.Path(ref.location)
        if not path.exists():
            raise KeyError(f"not found: {ref.location}")
        schema = self._get_schema()
        PicardChunk = schema.PicardChunk
        with open(path, "rb") as f:
            msg = PicardChunk.read(f)
        return msg.chunk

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
            import capnp
        except ImportError:
            return []
        schema = self._get_schema()
        PicardChunk = schema.PicardChunk
        refs = []
        for p in self._dir.glob("*.capnp.bin"):
            try:
                with open(p, "rb") as f:
                    msg = PicardChunk.read(f)
                chunk_str = msg.chunk
                mid = chunk_str.split(":")[2] if chunk_str.startswith("PCHK:") else ""
                if mid == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=str(p)))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            import capnp
            self._ensure_dir()
            return self._dir.is_dir()
        except Exception:
            return False
