"""Apache Thrift binary protocol adapter -- stores chunks as TBinaryProtocol-encoded files.

Encodes each chunk as a Thrift binary struct (field 1: string).  No thrift IDL
compilation needed; the binary protocol is implemented inline.

Requires: no external deps (pure stdlib struct encoding)
"""

from __future__ import annotations

import hashlib
import os
import pathlib
import struct
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "thrift-binary"

_API_DOCS_URL  = "https://thrift.apache.org/docs/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:cac42c31bc704b3e"
_AUTH_TYPE     = "none"
# TBinaryProtocol type constants
_TYPE_STRING = 11
_TYPE_STOP = 0


def _encode_thrift(token: str, chunk: str, manifest_id: str) -> bytes:
    """Encode three string fields as a minimal TBinaryProtocol struct."""
    def _field(field_id: int, value: str) -> bytes:
        data = value.encode("utf-8")
        return (
            struct.pack(">bH", _TYPE_STRING, field_id)
            + struct.pack(">I", len(data))
            + data
        )
    return _field(1, token) + _field(2, chunk) + _field(3, manifest_id) + bytes([_TYPE_STOP])


def _decode_thrift(raw: bytes) -> dict[str, str]:
    """Decode a minimal TBinaryProtocol struct into {field_id: value} dict."""
    pos = 0
    fields: dict[int, str] = {}
    while pos < len(raw):
        ftype = raw[pos]
        pos += 1
        if ftype == _TYPE_STOP:
            break
        field_id = struct.unpack_from(">H", raw, pos)[0]
        pos += 2
        if ftype == _TYPE_STRING:
            length = struct.unpack_from(">I", raw, pos)[0]
            pos += 4
            fields[field_id] = raw[pos:pos + length].decode("utf-8")
            pos += length
    return {1: "token", 2: "chunk", 3: "manifest_id"}.get(1, ""), fields


def _decode_fields(raw: bytes) -> tuple[str, str, str]:
    pos = 0
    fields: dict[int, str] = {}
    while pos < len(raw):
        ftype = raw[pos]
        pos += 1
        if ftype == _TYPE_STOP:
            break
        field_id = struct.unpack_from(">H", raw, pos)[0]
        pos += 2
        if ftype == _TYPE_STRING:
            length = struct.unpack_from(">I", raw, pos)[0]
            pos += 4
            fields[field_id] = raw[pos:pos + length].decode("utf-8")
            pos += length
    return fields.get(1, ""), fields.get(2, ""), fields.get(3, "")


class ThriftBinaryAdapter(Adapter):
    """Scatter chunks inside Thrift binary protocol files stored locally."""

    def __init__(self, *, storage_dir: str = "", max_chunk_bytes: int = 65536) -> None:
        self._dir = pathlib.Path(
            storage_dir or os.path.join(os.path.expanduser("~"), ".picard", "thrift")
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
            tags={"substrate": "thrift-binary-protocol"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        self._ensure_dir()
        token = hashlib.sha256(payload).hexdigest()[:24]
        manifest_id = encoded_chunk.split(":")[2] if encoded_chunk.startswith("PCHK:") else token
        raw = _encode_thrift(token, encoded_chunk, manifest_id)
        path = self._dir / f"{token}.thrift.bin"
        path.write_bytes(raw)
        return StoredChunkRef(adapter_name=_NAME, location=str(path))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = pathlib.Path(ref.location)
        if not path.exists():
            raise KeyError(f"not found: {ref.location}")
        _, chunk, _ = _decode_fields(path.read_bytes())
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
        refs = []
        for p in self._dir.glob("*.thrift.bin"):
            try:
                _, chunk_str, _ = _decode_fields(p.read_bytes())
                mid = chunk_str.split(":")[2] if chunk_str.startswith("PCHK:") else ""
                if mid == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=str(p)))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            self._ensure_dir()
            return self._dir.is_dir()
        except Exception:
            return False
