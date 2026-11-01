"""FlatBuffers adapter -- stores chunks in FlatBuffer binary files.

Builds a minimal FlatBuffer table with three string fields using the
flatbuffers Python builder API directly.  No .fbs IDL compilation needed.

Requires: pip install flatbuffers
"""

from __future__ import annotations

import hashlib
import os
import pathlib
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "flatbuffers"
_API_DOCS_URL  = "https://flatbuffers.dev/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:dde8ad3a5cba55e9"
_AUTH_TYPE     = "none"


def _build_flatbuffer(token: str, chunk: str, manifest_id: str) -> bytes:
    import flatbuffers
    from flatbuffers import builder as fb_builder
    builder = fb_builder.Builder(512)
    manifest_off = builder.CreateString(manifest_id)
    chunk_off = builder.CreateString(chunk)
    token_off = builder.CreateString(token)
    # Start a table with 3 fields (vtable: 3 slots)
    builder.StartObject(3)
    builder.PrependUOffsetTRelativeSlot(0, token_off, 0)
    builder.PrependUOffsetTRelativeSlot(1, chunk_off, 0)
    builder.PrependUOffsetTRelativeSlot(2, manifest_off, 0)
    root = builder.EndObject()
    builder.Finish(root)
    return bytes(builder.Output())


def _read_flatbuffer(data: bytes) -> tuple[str, str, str]:
    import flatbuffers
    from flatbuffers import number_types as N
    # Root offset is at byte 0 as a 32-bit little-endian int
    import struct
    root_offset = struct.unpack_from("<I", data, 0)[0]
    table_start = root_offset
    # vtable offset is at table_start (relative, signed)
    vtable_soffset = struct.unpack_from("<i", data, table_start)[0]
    vtable_pos = table_start - vtable_soffset
    # vtable: 2 bytes size, 2 bytes object size, then 2 bytes per field
    vtable_size = struct.unpack_from("<H", data, vtable_pos)[0]
    field_offsets = []
    num_fields = (vtable_size - 4) // 2
    for i in range(num_fields):
        fo = struct.unpack_from("<H", data, vtable_pos + 4 + i * 2)[0]
        field_offsets.append(fo)

    def _read_string(field_idx: int) -> str:
        if field_idx >= len(field_offsets) or field_offsets[field_idx] == 0:
            return ""
        field_off = field_offsets[field_idx]
        str_offset_pos = table_start + field_off
        str_offset = struct.unpack_from("<I", data, str_offset_pos)[0]
        str_start = str_offset_pos + str_offset
        str_len = struct.unpack_from("<I", data, str_start)[0]
        return data[str_start + 4:str_start + 4 + str_len].decode("utf-8")

    return _read_string(0), _read_string(1), _read_string(2)


class FlatBuffersAdapter(Adapter):
    """Scatter chunks inside FlatBuffer binary files stored locally."""

    def __init__(self, *, storage_dir: str = "", max_chunk_bytes: int = 65536) -> None:
        self._dir = pathlib.Path(
            storage_dir or os.path.join(os.path.expanduser("~"), ".picard", "flatbuffers")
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
            tags={"requires": "flatbuffers", "substrate": "flatbuffers-table"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import flatbuffers
        except ImportError:
            raise ImportError("flatbuffers required: pip install flatbuffers")
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        self._ensure_dir()
        token = hashlib.sha256(payload).hexdigest()[:24]
        manifest_id = encoded_chunk.split(":")[2] if encoded_chunk.startswith("PCHK:") else token
        raw = _build_flatbuffer(token, encoded_chunk, manifest_id)
        path = self._dir / f"{token}.fb"
        path.write_bytes(raw)
        return StoredChunkRef(adapter_name=_NAME, location=str(path))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        try:
            import flatbuffers
        except ImportError:
            raise ImportError("flatbuffers required")
        path = pathlib.Path(ref.location)
        if not path.exists():
            raise KeyError(f"not found: {ref.location}")
        _, chunk, _ = _read_flatbuffer(path.read_bytes())
        return chunk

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
            import flatbuffers
        except ImportError:
            return []
        refs = []
        for p in self._dir.glob("*.fb"):
            try:
                _, chunk_str, _ = _read_flatbuffer(p.read_bytes())
                mid = chunk_str.split(":")[2] if chunk_str.startswith("PCHK:") else ""
                if mid == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=str(p)))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            import flatbuffers
            self._ensure_dir()
            return self._dir.is_dir()
        except Exception:
            return False
