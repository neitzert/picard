"""Hessian binary protocol adapter -- stores chunks as Hessian-encoded files.

Hessian is a compact binary serialization protocol originally from Caucho.
This implementation encodes a minimal Hessian 2.0 object manually.

No external dependencies.  The encoding is a strict subset of the Hessian 2.0
wire format sufficient for a map with three string fields.
"""

from __future__ import annotations

import hashlib
import os
import pathlib
import struct
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "hessian"
_API_DOCS_URL  = "http://hessian.caucho.com/doc/hessian-serialization.html"
_API_VERSION   = "2.0"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:4fe87466a3e4cdc4"
_AUTH_TYPE     = "none"

# Hessian 2.0 type codes
_H_MAP = 0x4D          # 'M' -- typed map
_H_MAP_UNTYPED = 0x48  # 'H' -- untyped map
_H_MAP_END = 0x5A      # 'Z'
_H_STRING_SHORT = 0x00  # 0x00-0x1F: short string (len in low bits)


def _encode_string(s: str) -> bytes:
    """Encode a string in Hessian 2.0 compact format."""
    b = s.encode("utf-8")
    length = len(b)
    if length <= 31:
        return bytes([length]) + b
    elif length <= 1023:
        return bytes([0x30 + (length >> 8), length & 0xFF]) + b
    else:
        chunks = []
        while len(b) > 0:
            chunk = b[:0x8000]
            b = b[0x8000:]
            if b:
                chunks.append(struct.pack(">BH", 0x52, len(chunk)) + chunk)
            else:
                chunks.append(struct.pack(">BH", 0x53, len(chunk)) + chunk)
        return b"".join(chunks)


def _decode_string(raw: bytes, pos: int) -> tuple[str, int]:
    """Decode a Hessian string starting at pos. Returns (string, new_pos)."""
    tag = raw[pos]
    pos += 1
    if tag <= 31:
        length = tag
        s = raw[pos:pos + length].decode("utf-8")
        return s, pos + length
    elif 0x30 <= tag <= 0x33:
        length = ((tag - 0x30) << 8) | raw[pos]
        pos += 1
        s = raw[pos:pos + length].decode("utf-8")
        return s, pos + length
    elif tag == 0x52:  # chunk
        length = struct.unpack_from(">H", raw, pos)[0]
        pos += 2
        partial = raw[pos:pos + length].decode("utf-8")
        pos += length
        rest, pos = _decode_string(raw, pos)
        return partial + rest, pos
    elif tag == 0x53:  # final chunk
        length = struct.unpack_from(">H", raw, pos)[0]
        pos += 2
        s = raw[pos:pos + length].decode("utf-8")
        return s, pos + length
    else:
        raise ValueError(f"unexpected Hessian tag at pos {pos}: {tag:#x}")


def _encode_hessian(token: str, chunk: str, manifest_id: str) -> bytes:
    out = bytes([_H_MAP_UNTYPED])
    for k, v in [("token", token), ("chunk", chunk), ("manifest_id", manifest_id)]:
        out += _encode_string(k) + _encode_string(v)
    out += bytes([_H_MAP_END])
    return out


def _decode_hessian(raw: bytes) -> tuple[str, str, str]:
    assert raw[0] == _H_MAP_UNTYPED, f"not a Hessian untyped map: {raw[0]:#x}"
    pos = 1
    fields: dict[str, str] = {}
    while pos < len(raw) and raw[pos] != _H_MAP_END:
        key, pos = _decode_string(raw, pos)
        val, pos = _decode_string(raw, pos)
        fields[key] = val
    return fields.get("token", ""), fields.get("chunk", ""), fields.get("manifest_id", "")


class HessianAdapter(Adapter):
    """Scatter chunks inside Hessian binary protocol files stored locally."""

    def __init__(self, *, storage_dir: str = "", max_chunk_bytes: int = 65536) -> None:
        self._dir = pathlib.Path(
            storage_dir or os.path.join(os.path.expanduser("~"), ".picard", "hessian")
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
            tags={"substrate": "hessian-2-binary-protocol"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        self._ensure_dir()
        token = hashlib.sha256(payload).hexdigest()[:24]
        manifest_id = encoded_chunk.split(":")[2] if encoded_chunk.startswith("PCHK:") else token
        raw = _encode_hessian(token, encoded_chunk, manifest_id)
        path = self._dir / f"{token}.hessian"
        path.write_bytes(raw)
        return StoredChunkRef(adapter_name=_NAME, location=str(path))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = pathlib.Path(ref.location)
        if not path.exists():
            raise KeyError(f"not found: {ref.location}")
        _, chunk, _ = _decode_hessian(path.read_bytes())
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
        for p in self._dir.glob("*.hessian"):
            try:
                _, chunk_str, _ = _decode_hessian(p.read_bytes())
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
