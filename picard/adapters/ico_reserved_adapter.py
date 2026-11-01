"""ICO reserved field adapter -- stores chunks in ICO/CUR file reserved bytes.

The ICO format has reserved fields in both the ICONDIR header and each
ICONDIRENTRY.  Each write_chunk creates a minimal 1x1 ICO with chunk
data encoded in a custom extra data section appended after the image
data, pointed to by an entry reserved field repurposed as an offset.

For simplicity: chunk data is appended at the end and the ICO ICONDIRENTRY
reserved2 field stores the data length (up to 65535 bytes).  The actual
icon image is a 1x1 white pixel BMP-in-ICO.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "ico-reserved"
_API_DOCS_URL  = "https://learn.microsoft.com/en-us/windows/win32/uxguide/vis-icons"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:d77aac0bb9bfc622"
_AUTH_TYPE     = "none"

_BMP_1X1_WHITE = (
    b"\x28\x00\x00\x00"
    b"\x01\x00\x00\x00"
    b"\x02\x00\x00\x00"
    b"\x01\x00"
    b"\x18\x00"
    b"\x00\x00\x00\x00"
    b"\x06\x00\x00\x00"
    b"\x00\x00\x00\x00"
    b"\x00\x00\x00\x00"
    b"\x00\x00\x00\x00"
    b"\x00\x00\x00\x00"
    b"\xff\xff\xff\x00"
    b"\x00\x00\x00\x00"
    b"\x00\x00\x00\x00"
)

_BMP_SIZE = len(_BMP_1X1_WHITE)


def _build_ico(payload: bytes) -> bytes:
    payload_len = len(payload)
    if payload_len > 65535:
        raise ValueError(f"payload too large for ICO reserved field: {payload_len}")

    ico_dir = struct.pack("<HHH", 0, 1, 1)
    image_offset = 6 + 16
    entry = struct.pack(
        "<BBBBHHIH",
        1, 1,
        0,
        0,
        1,
        24,
        _BMP_SIZE,
        image_offset,
    ) + struct.pack("<H", payload_len)
    return ico_dir + entry + _BMP_1X1_WHITE + payload


def _extract_payload(ico_bytes: bytes) -> bytes:
    if len(ico_bytes) < 22:
        raise ValueError("truncated ICO")
    count = struct.unpack("<H", ico_bytes[4:6])[0]
    if count < 1:
        raise ValueError("empty ICO")
    entry_offset = 6
    bmp_size = struct.unpack("<I", ico_bytes[entry_offset + 8 : entry_offset + 12])[0]
    bmp_offset = struct.unpack("<H", ico_bytes[entry_offset + 12 : entry_offset + 14])[0]
    payload_len = struct.unpack("<H", ico_bytes[entry_offset + 14 : entry_offset + 16])[0]
    payload_start = bmp_offset + bmp_size
    return ico_bytes[payload_start : payload_start + payload_len]


class IcoReservedAdapter(Adapter):
    """Store chunks in ICO file extra data section."""

    def __init__(
        self,
        output_dir: str | Path,
        *,
        max_chunk_bytes: int = 65535,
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
            tags={"substrate": "ico-extra-data", "format": "ico"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.ico"
            path.write_bytes(_build_ico(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"icores://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("icores://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_payload(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("icores://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"icores://{f}")
            for f in self._dir.glob("*.ico")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.ico"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
