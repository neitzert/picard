"""AVI JUNK chunk adapter -- stores chunks in AVI JUNK padding chunks.

The JUNK chunk in AVI files is used for alignment padding and may contain
arbitrary data.  Each write_chunk creates a minimal valid AVI file (empty,
no video frames) with chunk data embedded in the JUNK chunk.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "avi-junk"

_MARKER = b"PICARD\x00"
_API_DOCS_URL  = "https://docs.microsoft.com/en-us/windows/win32/directshow/avi-riff-file-reference"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:81eadab7c0df1dc7"
_AUTH_TYPE     = "none"


def _riff_chunk(id4: bytes, data: bytes) -> bytes:
    padded = data + (b"\x00" if len(data) % 2 else b"")
    return id4 + struct.pack("<I", len(data)) + padded


def _riff_list(list_type: bytes, data: bytes) -> bytes:
    size = 4 + len(data)
    return b"LIST" + struct.pack("<I", size) + list_type + data


def _build_avi(payload: bytes) -> bytes:
    marked_payload = _MARKER + payload
    avih_data = struct.pack("<IIIIIIIIIIIIII",
        33333, 0, 0, 0x00000110, 0, 0, 0, 0, 320, 240, 0, 0, 0, 0
    )
    avih = _riff_chunk(b"avih", avih_data)
    hdrl = _riff_list(b"hdrl", avih)
    junk = _riff_chunk(b"JUNK", marked_payload)
    movi = _riff_list(b"movi", b"")
    avi_body = b"AVI " + hdrl + junk + movi
    return b"RIFF" + struct.pack("<I", len(avi_body)) + avi_body


def _extract_payload(avi_bytes: bytes) -> bytes:
    if avi_bytes[:4] != b"RIFF" or avi_bytes[8:12] != b"AVI ":
        raise ValueError("not an AVI file")
    i = 12
    while i < len(avi_bytes) - 8:
        chunk_id = avi_bytes[i : i + 4]
        chunk_len = struct.unpack("<I", avi_bytes[i + 4 : i + 8])[0]
        if chunk_id == b"JUNK":
            data = avi_bytes[i + 8 : i + 8 + chunk_len]
            if data.startswith(_MARKER):
                return data[len(_MARKER):]
        elif chunk_id == b"LIST":
            i += 12
            continue
        i += 8 + chunk_len + (chunk_len % 2)
    raise ValueError("no PICARD JUNK chunk in AVI")


class AviJunkAdapter(Adapter):
    """Store chunks in AVI JUNK chunks."""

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
            tags={"substrate": "avi-junk-chunk", "format": "avi"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.avi"
            path.write_bytes(_build_avi(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"avijunk://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("avijunk://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_payload(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("avijunk://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"avijunk://{f}")
            for f in self._dir.glob("*.avi")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.avi"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
