"""PNG tEXt chunk adapter -- stores chunks in PNG ancillary text chunks.

Each write_chunk produces a minimal 1x1 PNG with chunk data in a tEXt
chunk (keyword "picard", text = encoded_chunk).  Structurally valid PNG;
any viewer opens it as a white 1x1 pixel.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
import zlib
from pathlib import Path
from typing import Sequence

_API_DOCS_URL  = "https://www.w3.org/TR/PNG/"
_API_VERSION   = "1.2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "png-chunk"

_PNG_SIG = b"\x89PNG\r\n\x1a\n"


def _chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _build_png(payload: bytes) -> bytes:
    ihdr_data = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat_data = zlib.compress(b"\x00\xff\xff\xff")
    text_data = b"picard\x00" + payload
    return (
        _PNG_SIG
        + _chunk(b"IHDR", ihdr_data)
        + _chunk(b"tEXt", text_data)
        + _chunk(b"IDAT", idat_data)
        + _chunk(b"IEND", b"")
    )


def _extract_text(png_bytes: bytes) -> bytes:
    i = 8
    while i < len(png_bytes) - 11:
        length = struct.unpack(">I", png_bytes[i : i + 4])[0]
        chunk_type = png_bytes[i + 4 : i + 8]
        data = png_bytes[i + 8 : i + 8 + length]
        if chunk_type == b"tEXt" and data.startswith(b"picard\x00"):
            return data[7:]
        i += 12 + length
    raise ValueError("no picard tEXt chunk found in PNG")


class PngChunkAdapter(Adapter):
    """Store chunks in PNG tEXt ancillary chunks."""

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
            tags={"substrate": "png-text-chunk", "format": "png"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.png"
            path.write_bytes(_build_png(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"pngchunk://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("pngchunk://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_text(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("pngchunk://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"pngchunk://{f}")
            for f in self._dir.glob("*.png")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.png"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
