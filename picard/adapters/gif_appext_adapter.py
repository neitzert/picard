"""GIF Application Extension adapter -- stores chunks in GIF app extension blocks.

Each write_chunk creates a minimal 1x1 GIF89a with chunk data in a
Netscape-style Application Extension block using application "PICARDST"
(authenticator "1.0").  Structurally valid GIF; any viewer opens it as
a 1x1 pixel transparent image.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "gif-appext"
_API_DOCS_URL  = "https://www.w3.org/Graphics/GIF/spec-gif89a.txt"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:c755d7a3b4ec3fda"
_AUTH_TYPE     = "none"
_APP_ID = b"PICARDST"
_APP_AUTH = b"1.0"


def _sub_blocks(data: bytes) -> bytes:
    out = bytearray()
    for i in range(0, len(data), 255):
        block = data[i : i + 255]
        out.append(len(block))
        out.extend(block)
    out.append(0x00)
    return bytes(out)


def _build_gif(payload: bytes) -> bytes:
    header = b"GIF89a"
    lsd = struct.pack("<HHBBB", 1, 1, 0x00, 0, 0)
    image_desc = struct.pack("<BHHHHB", 0x2C, 0, 0, 1, 1, 0x00)
    color_table = b"\xff\xff\xff\x00\x00\x00"
    lzw_data = b"\x02\x01\x01\x00"
    app_ext = (
        b"\x21\xff"
        b"\x0b"
        + _APP_ID
        + _APP_AUTH
        + _sub_blocks(payload)
    )
    trailer = b"\x3b"
    return header + lsd + color_table + app_ext + image_desc + lzw_data + trailer


def _extract_appext(gif_bytes: bytes) -> bytes:
    i = 6
    width_bytes = gif_bytes[i : i + 2]
    flags = gif_bytes[i + 4]
    gct_size = flags & 0x07
    if flags & 0x80:
        i += 7 + 3 * (2 ** (gct_size + 1))
    else:
        i += 7

    while i < len(gif_bytes):
        if gif_bytes[i] == 0x3B:
            break
        if gif_bytes[i] == 0x21:
            label = gif_bytes[i + 1]
            if label == 0xFF:
                block_size = gif_bytes[i + 2]
                app_id = gif_bytes[i + 3 : i + 11]
                app_auth = gif_bytes[i + 11 : i + 14]
                if app_id == _APP_ID and app_auth == _APP_AUTH:
                    data = bytearray()
                    j = i + 14
                    while j < len(gif_bytes):
                        blen = gif_bytes[j]
                        if blen == 0:
                            break
                        data.extend(gif_bytes[j + 1 : j + 1 + blen])
                        j += 1 + blen
                    return bytes(data)
                i += 3 + block_size
                while gif_bytes[i]:
                    i += gif_bytes[i] + 1
                i += 1
            elif label == 0xF9:
                i += 8
            else:
                i += 2
                while gif_bytes[i]:
                    i += gif_bytes[i] + 1
                i += 1
        elif gif_bytes[i] == 0x2C:
            flags2 = gif_bytes[i + 9]
            lct_size = flags2 & 0x07
            i += 10
            if flags2 & 0x80:
                i += 3 * (2 ** (lct_size + 1))
            i += 1
            while gif_bytes[i]:
                i += gif_bytes[i] + 1
            i += 1
        else:
            i += 1

    raise ValueError("PICARD Application Extension not found in GIF")


class GifAppExtAdapter(Adapter):
    """Store chunks in GIF Application Extension blocks."""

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
            tags={"substrate": "gif-application-extension", "format": "gif"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.gif"
            path.write_bytes(_build_gif(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"gifapp://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("gifapp://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_appext(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("gifapp://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"gifapp://{f}")
            for f in self._dir.glob("*.gif")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.gif"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
