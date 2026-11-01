"""JPEG COM marker adapter -- stores chunks in JPEG comment markers.

Each write_chunk creates a minimal JPEG with chunk data in the COM
(0xFFFE) marker.  The result is a structurally valid JPEG that any
viewer opens as a grey 1x1 image.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_JPEG_SOI = b"\xff\xd8"
_JPEG_APP0 = (
    b"\xff\xe0"
    b"\x00\x10"
    b"JFIF\x00"
    b"\x01\x01"
    b"\x00"
    b"\x00\x01\x00\x01"
    b"\x00\x00"
)
_JPEG_SOF0 = b"\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00"
_JPEG_DHT = (
    b"\xff\xc4\x00\x1f\x00\x00\x01\x05\x01\x01\x01\x01\x01\x01\x00\x00"
    b"\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b"
)
_JPEG_SOS = b"\xff\xda\x00\x08\x01\x01\x00\x00?\x00\xf5\x28\xa1\x4f\xff\xd9"
_NAME = "jpeg-com"
_API_DOCS_URL  = "https://jpeg.org/jpeg/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:778d16dc5fcc426e"
_AUTH_TYPE     = "none"


def _build_jpeg(data: bytes) -> bytes:
    payload_len = len(data) + 2
    com_marker = b"\xff\xfe" + struct.pack(">H", payload_len) + data
    return _JPEG_SOI + _JPEG_APP0 + com_marker + _JPEG_SOF0 + _JPEG_DHT + _JPEG_SOS


def _extract_com(jpeg_bytes: bytes) -> bytes:
    i = 2
    while i < len(jpeg_bytes) - 3:
        marker = jpeg_bytes[i : i + 2]
        if marker == b"\xff\xfe":
            length = struct.unpack(">H", jpeg_bytes[i + 2 : i + 4])[0]
            return jpeg_bytes[i + 4 : i + 2 + length]
        if marker[0] != 0xFF:
            break
        length = struct.unpack(">H", jpeg_bytes[i + 2 : i + 4])[0]
        i += 2 + length
    raise ValueError("no COM marker found in JPEG")


class JpegComAdapter(Adapter):
    """Store chunks in JPEG COM (comment) markers."""

    def __init__(
        self,
        output_dir: str | Path,
        *,
        max_chunk_bytes: int = 65533,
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
            tags={"substrate": "jpeg-com-marker", "format": "jpeg"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.jpg"
            path.write_bytes(_build_jpeg(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"jpegcom://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("jpegcom://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_com(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("jpegcom://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"jpegcom://{f}")
            for f in self._dir.glob("*.jpg")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.jpg"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
