"""BMP reserved field adapter -- stores chunks appended after BMP image data.

The BMP file format has two 2-byte reserved fields in the BITMAPFILEHEADER
(reserved1, reserved2) that are nominally zero.  We use them to store the
length of a payload appended after the pixel data.  This produces a valid
BMP (all viewers open it as a 1x1 white pixel) with chunk data appended.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "bmp-reserved"
_API_DOCS_URL  = "https://learn.microsoft.com/en-us/windows/win32/gdi/bitmap-storage"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:becec400c8d870dc"
_AUTH_TYPE     = "none"

_DIB_HEADER_SIZE = 40
_PIXEL_DATA = b"\xff\xff\xff\x00"
_PIXEL_DATA_SIZE = 4


def _build_bmp(payload: bytes) -> bytes:
    payload_len = len(payload)
    if payload_len > 0xFFFFFFFF:
        raise ValueError("payload too large")
    file_size = 14 + _DIB_HEADER_SIZE + _PIXEL_DATA_SIZE + payload_len
    pixel_offset = 14 + _DIB_HEADER_SIZE
    lo = payload_len & 0xFFFF
    hi = (payload_len >> 16) & 0xFFFF
    file_header = struct.pack(
        "<2sIHHI",
        b"BM",
        file_size,
        lo,
        hi,
        pixel_offset,
    )
    dib_header = struct.pack(
        "<IiiHHIIiiII",
        _DIB_HEADER_SIZE,
        1,
        -1,
        1,
        24,
        0,
        _PIXEL_DATA_SIZE,
        2835,
        2835,
        0,
        0,
    )
    return file_header + dib_header + _PIXEL_DATA + payload


def _extract_payload(bmp_bytes: bytes) -> bytes:
    if len(bmp_bytes) < 14:
        raise ValueError("truncated BMP")
    sig = bmp_bytes[:2]
    if sig != b"BM":
        raise ValueError("not a BMP file")
    lo = struct.unpack("<H", bmp_bytes[6:8])[0]
    hi = struct.unpack("<H", bmp_bytes[8:10])[0]
    payload_len = lo | (hi << 16)
    if payload_len == 0:
        raise ValueError("no PICARD payload in BMP")
    pixel_offset = struct.unpack("<I", bmp_bytes[10:14])[0]
    dib_size = struct.unpack("<I", bmp_bytes[14:18])[0]
    width = abs(struct.unpack("<i", bmp_bytes[18:22])[0])
    height = abs(struct.unpack("<i", bmp_bytes[22:26])[0])
    bpp = struct.unpack("<H", bmp_bytes[28:30])[0]
    row_size = ((bpp * width + 31) // 32) * 4
    image_size = row_size * height
    payload_start = pixel_offset + image_size
    return bmp_bytes[payload_start : payload_start + payload_len]


class BmpReservedAdapter(Adapter):
    """Store chunks appended to BMP files, length in reserved header fields."""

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
            tags={"substrate": "bmp-reserved-fields", "format": "bmp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.bmp"
            path.write_bytes(_build_bmp(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"bmpres://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("bmpres://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_payload(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("bmpres://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"bmpres://{f}")
            for f in self._dir.glob("*.bmp")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.bmp"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
