"""Protobuf unknown-field adapter -- stores chunks as protobuf field 9999.

Encodes each chunk as raw protobuf wire format using field tag 9999
(length-delimited type 2).  Uses only stdlib -- no protobuf compiler
or generated code required.  Stores files locally.
"""

from __future__ import annotations

import os
import pathlib
import struct
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "protobuf-unknown-field"
_FIELD_NUMBER = 9999
_WIRE_TYPE = 2  # length-delimited
_API_DOCS_URL  = "https://protobuf.dev/reference/protobuf/proto3-spec/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:379a42cd91daf54e"
_AUTH_TYPE     = "none"


def _encode_varint(value: int) -> bytes:
    bits = []
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            bits.append(byte | 0x80)
        else:
            bits.append(byte)
            break
    return bytes(bits)


def _decode_varint(data: bytes, pos: int) -> tuple[int, int]:
    result = 0
    shift = 0
    while True:
        byte = data[pos]
        pos += 1
        result |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            break
        shift += 7
    return result, pos


def _encode_field(field_number: int, wire_type: int, payload: bytes) -> bytes:
    tag = (field_number << 3) | wire_type
    return _encode_varint(tag) + _encode_varint(len(payload)) + payload


def _decode_field(data: bytes) -> tuple[int, int, bytes]:
    tag, pos = _decode_varint(data, 0)
    field_number = tag >> 3
    wire_type = tag & 0x07
    if wire_type != 2:
        raise ValueError(f"unexpected wire type: {wire_type}")
    length, pos = _decode_varint(data, pos)
    payload = data[pos: pos + length]
    return field_number, wire_type, payload


class ProtobufUnknownFieldAdapter(Adapter):
    """Scatter chunks in protobuf field-9999 containers stored locally."""

    def __init__(
        self,
        *,
        storage_dir: str = "",
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._dir = pathlib.Path(storage_dir or os.path.join(os.getcwd(), ".picard_proto"))
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            tags={
                "substrate": "protobuf-unknown-field",
                "format": "protobuf-wire-tag-9999",
            },
        )

    def _ensure_dir(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        self._ensure_dir()
        import hashlib
        chunk_id = hashlib.sha256(payload).hexdigest()[:24]
        pb_data = _encode_field(_FIELD_NUMBER, _WIRE_TYPE, payload)
        path = self._dir / f"{chunk_id}.pb"
        path.write_bytes(pb_data)
        return StoredChunkRef(adapter_name=_NAME, location=str(path))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = pathlib.Path(ref.location)
        if not path.exists():
            raise KeyError(f"file not found: {ref.location}")
        pb_data = path.read_bytes()
        _, _, payload = _decode_field(pb_data)
        return payload.decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = pathlib.Path(ref.location)
        if path.exists():
            path.unlink()
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not self._dir.exists():
            return []
        from picard.chunker import Chunk
        refs = []
        for pb_file in self._dir.glob("*.pb"):
            try:
                pb_data = pb_file.read_bytes()
                _, _, payload = _decode_field(pb_data)
                chunk_str = payload.decode("utf-8")
                if Chunk.decode(chunk_str).manifest_id == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=str(pb_file)))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            self._ensure_dir()
            return self._dir.is_dir()
        except Exception:
            return False
