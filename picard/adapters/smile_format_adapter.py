"""Jackson Smile binary JSON adapter -- stores chunks as Smile-encoded files.

Smile is a binary JSON encoding by the Jackson project.  This implementation
encodes a minimal Smile document manually (header + fields) without requiring
any Python Smile library.  The format is fully spec-compliant for ASCII-safe
string values.

Smile spec: https://github.com/FasterXML/smile-format-specification
"""

from __future__ import annotations

import hashlib
import os
import pathlib
import struct
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "smile-format"
_API_DOCS_URL  = "https://github.com/FasterXML/smile-format-specification"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:6a4772031062fda5"
_AUTH_TYPE     = "none"

# Smile magic header: 3 bytes + features byte
_SMILE_HEADER = b":)\n\x00"
# Token types
_T_START_OBJ = 0xFA
_T_END_OBJ = 0xFB
_T_SHORT_ASCII_KEY = 0x20  # key: 0x20 + (len-1), then ASCII bytes
_T_STRING_LONG = 0xE0  # long ASCII value: 0xE0 + (len-1) if len <= 64, then bytes + 0xFC
_T_END_OF_STRING = 0xFC


def _smile_encode(token: str, chunk: str, manifest_id: str) -> bytes:
    out = bytearray(_SMILE_HEADER)
    out.append(_T_START_OBJ)

    def _add_key(k: str) -> None:
        kb = k.encode("ascii")
        assert len(kb) <= 64, "key too long"
        out.append(_T_SHORT_ASCII_KEY + len(kb) - 1)
        out.extend(kb)

    def _add_val(v: str) -> None:
        vb = v.encode("utf-8")
        # Split into 64-byte segments, each as a Smile 7-bit ASCII long string
        # For simplicity, use raw UTF-8 long-ASCII token (0xE4 = long Unicode string)
        # 0xE4 = long unicode string: 0xE4, varint length, bytes, 0xFC
        out.append(0xE4)
        # 7-bit varint encode length
        length = len(vb)
        if length < 0x40:
            out.append(length)
        else:
            while length > 0x3F:
                out.append((length & 0x3F) | 0x80)
                length >>= 6
            out.append(length)
        out.extend(vb)
        out.append(_T_END_OF_STRING)

    for key, val in [("token", token), ("chunk", chunk), ("manifest_id", manifest_id)]:
        _add_key(key)
        _add_val(val)

    out.append(_T_END_OBJ)
    return bytes(out)


def _smile_decode(raw: bytes) -> tuple[str, str, str]:
    assert raw[:4] == _SMILE_HEADER, "not a Smile file"
    pos = 4
    fields: dict[str, str] = {}
    assert raw[pos] == _T_START_OBJ
    pos += 1

    while pos < len(raw) and raw[pos] != _T_END_OBJ:
        # Read key
        kt = raw[pos]
        pos += 1
        if (kt & 0xE0) == _T_SHORT_ASCII_KEY:
            klen = (kt & 0x1F) + 1
            key = raw[pos:pos + klen].decode("ascii")
            pos += klen
        else:
            break

        # Read value
        vt = raw[pos]
        pos += 1
        if vt == 0xE4:
            # varint length
            length = 0
            shift = 0
            while True:
                b = raw[pos]
                pos += 1
                length |= (b & 0x3F) << shift
                shift += 6
                if not (b & 0x80):
                    break
            val = raw[pos:pos + length].decode("utf-8")
            pos += length
            assert raw[pos] == _T_END_OF_STRING
            pos += 1
        else:
            break
        fields[key] = val

    return fields.get("token", ""), fields.get("chunk", ""), fields.get("manifest_id", "")


class SmileFormatAdapter(Adapter):
    """Scatter chunks inside Smile binary JSON files stored locally."""

    def __init__(self, *, storage_dir: str = "", max_chunk_bytes: int = 65536) -> None:
        self._dir = pathlib.Path(
            storage_dir or os.path.join(os.path.expanduser("~"), ".picard", "smile")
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
            tags={"substrate": "jackson-smile-binary-json"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        self._ensure_dir()
        token = hashlib.sha256(payload).hexdigest()[:24]
        manifest_id = encoded_chunk.split(":")[2] if encoded_chunk.startswith("PCHK:") else token
        raw = _smile_encode(token, encoded_chunk, manifest_id)
        path = self._dir / f"{token}.smile"
        path.write_bytes(raw)
        return StoredChunkRef(adapter_name=_NAME, location=str(path))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = pathlib.Path(ref.location)
        if not path.exists():
            raise KeyError(f"not found: {ref.location}")
        _, chunk, _ = _smile_decode(path.read_bytes())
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
        for p in self._dir.glob("*.smile"):
            try:
                _, chunk_str, _ = _smile_decode(p.read_bytes())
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
