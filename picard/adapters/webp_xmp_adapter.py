"""WebP XMP metadata adapter -- stores chunks in WebP XMP metadata chunks.

Each write_chunk creates a minimal WebP file (1x1 white lossless image)
with chunk data embedded in an XMP metadata chunk.  Structurally valid
WebP; any viewer opens it as a 1x1 white pixel.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "webp-xmp"
_API_DOCS_URL  = "https://developers.google.com/speed/webp/docs/riff_container"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:d6281500a38f2749"
_AUTH_TYPE     = "none"

_VP8L_1X1_WHITE = bytes([
    0x52, 0x49, 0x46, 0x46,
    0x00, 0x00, 0x00, 0x00,
    0x57, 0x45, 0x42, 0x50,
    0x56, 0x50, 0x38, 0x4C,
    0x07, 0x00, 0x00, 0x00,
    0x2F, 0x00, 0x00, 0x00,
    0xFE, 0xFF, 0x8F, 0x88,
    0x00, 0x00,
])


def _build_webp(payload: bytes) -> bytes:
    xmp_data = (
        b'<?xpacket begin="\xef\xbb\xbf" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        b"<x:xmpmeta xmlns:x=\"adobe:ns:meta/\">"
        b"<rdf:RDF xmlns:rdf=\"http://www.w3.org/1999/02/22-rdf-syntax-ns#\">"
        b"<rdf:Description xmlns:picard=\"http://picard.store/ns/\">"
        b"<picard:chunk>"
        + payload
        + b"</picard:chunk>"
        b"</rdf:Description></rdf:RDF></x:xmpmeta>"
        b'<?xpacket end="w"?>'
    )
    if len(xmp_data) % 2:
        xmp_data += b"\x00"

    vp8l_data = bytes([0x2F, 0x00, 0x00, 0x00, 0xFE, 0xFF, 0x8F, 0x88, 0x00, 0x00])
    if len(vp8l_data) % 2:
        vp8l_data += b"\x00"

    vp8l_chunk = b"VP8L" + struct.pack("<I", 10) + vp8l_data
    xmp_chunk = b"XMP " + struct.pack("<I", len(xmp_data)) + xmp_data

    body = b"WEBP" + vp8l_chunk + xmp_chunk
    return b"RIFF" + struct.pack("<I", len(body)) + body


def _extract_xmp(webp_bytes: bytes) -> bytes:
    i = 12
    while i < len(webp_bytes) - 8:
        chunk_id = webp_bytes[i : i + 4]
        chunk_len = struct.unpack("<I", webp_bytes[i + 4 : i + 8])[0]
        chunk_data = webp_bytes[i + 8 : i + 8 + chunk_len]
        if chunk_id == b"XMP ":
            start = chunk_data.find(b"<picard:chunk>")
            end = chunk_data.find(b"</picard:chunk>")
            if start >= 0 and end > start:
                return chunk_data[start + 14 : end]
        i += 8 + chunk_len + (chunk_len % 2)
    raise ValueError("no picard XMP chunk in WebP")


class WebpXmpAdapter(Adapter):
    """Store chunks in WebP XMP metadata chunks."""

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
            tags={"substrate": "webp-xmp-chunk", "format": "webp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.webp"
            path.write_bytes(_build_webp(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"webpxmp://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("webpxmp://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_xmp(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("webpxmp://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"webpxmp://{f}")
            for f in self._dir.glob("*.webp")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.webp"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
