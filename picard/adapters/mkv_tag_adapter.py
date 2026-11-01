"""Matroska (MKV) tag adapter -- stores chunks in MKV SimpleTag elements.

Each write_chunk creates a minimal MKV file with chunk data stored in a
Tags/Tag/SimpleTag element with TagName "PICARD".  MKV uses EBML encoding;
this adapter writes EBML directly without external libraries.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "mkv-tag"
_API_DOCS_URL  = "https://www.matroska.org/technical/specs/index.html"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:6046f6c2bb262509"
_AUTH_TYPE     = "none"


def _vint(n: int) -> bytes:
    if n < 0x7F:
        return bytes([n | 0x80])
    if n < 0x3FFF:
        return struct.pack(">H", n | 0x4000)
    if n < 0x1FFFFF:
        b = struct.pack(">I", n | 0x200000)[1:]
        return b
    raise ValueError(f"vint overflow: {n}")


def _ebml_elem(elem_id: bytes, data: bytes) -> bytes:
    return elem_id + _vint(len(data)) + data


def _ebml_str(data: str) -> bytes:
    return data.encode("utf-8")


def _build_mkv(payload: bytes) -> bytes:
    tag_name = _ebml_elem(b"\x45\xA3", b"PICARD")
    tag_string = _ebml_elem(b"\x44\x87", payload)
    simple_tag = _ebml_elem(b"\x67\xC8", tag_name + tag_string)
    tag = _ebml_elem(b"\x73\x73", simple_tag)
    tags = _ebml_elem(b"\x12\x54\xC3\x67", tag)

    seg_info = _ebml_elem(b"\x15\x49\xA9\x66",
        _ebml_elem(b"\x73\xA4", b"\x00" * 16) +
        _ebml_elem(b"\x2A\xD7\xB1", struct.pack(">Q", 1000000)) +
        _ebml_elem(b"\x44\x89", b"picard-store\x00")
    )

    segment_body = seg_info + tags
    segment = _ebml_elem(b"\x18\x53\x80\x67", segment_body)

    ebml_header = _ebml_elem(b"\x1A\x45\xDF\xA3",
        _ebml_elem(b"\x42\x86", b"\x01") +
        _ebml_elem(b"\x42\xF7", b"\x01") +
        _ebml_elem(b"\x42\xF2", b"\x04") +
        _ebml_elem(b"\x42\xF3", b"\x08") +
        _ebml_elem(b"\x42\x82", b"matroska") +
        _ebml_elem(b"\x42\x87", b"\x04") +
        _ebml_elem(b"\x42\x85", b"\x02")
    )
    return ebml_header + segment


def _extract_tag(mkv_bytes: bytes) -> bytes:
    search = b"PICARD"
    i = mkv_bytes.find(search)
    if i < 0:
        raise ValueError("no PICARD tag found in MKV")
    j = i + len(search)
    while j < len(mkv_bytes) - 3:
        if mkv_bytes[j] == 0x44 and mkv_bytes[j + 1] == 0x87:
            size_byte = mkv_bytes[j + 2]
            if size_byte & 0x80:
                size = size_byte & 0x7F
                return mkv_bytes[j + 3 : j + 3 + size]
            elif size_byte & 0x40:
                size = ((size_byte & 0x3F) << 8) | mkv_bytes[j + 3]
                return mkv_bytes[j + 4 : j + 4 + size]
        j += 1
    raise ValueError("TagString not found after PICARD TagName in MKV")


class MkvTagAdapter(Adapter):
    """Store chunks in Matroska MKV Tags/SimpleTag elements."""

    def __init__(
        self,
        output_dir: str | Path,
        *,
        max_chunk_bytes: int = 1_048_576,
    ) -> None:
        self._dir = Path(output_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=True,
            rate_limit_per_min=120,
            tags={"substrate": "mkv-simpletag", "format": "mkv"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.mkv"
            path.write_bytes(_build_mkv(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"mkvtag://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("mkvtag://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_tag(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("mkvtag://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"mkvtag://{f}")
            for f in self._dir.glob("*.mkv")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.mkv"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
