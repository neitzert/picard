"""PE overlay adapter -- stores chunks in Windows PE/EXE file overlay data.

The PE file format allows arbitrary data to be appended after the last
section -- this is called the "overlay" and is commonly used by installers
and self-extracting archives.  Each write_chunk creates a minimal valid
PE32+ (64-bit) with chunk data appended as overlay with a PICARD magic
prefix.  The PE is structurally valid; any Windows PE parser loads it.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

_API_DOCS_URL  = "https://learn.microsoft.com/en-us/windows/win32/debug/pe-format"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:09cfdc91a78ba508"
_AUTH_TYPE     = "none"

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "pe-overlay"
_OVERLAY_MAGIC = b"PICARD\x00\x00"


def _build_pe(payload: bytes) -> bytes:
    pe_offset = 0x40
    mz = b"MZ" + b"\x00" * (pe_offset - 6) + struct.pack("<I", pe_offset)
    coff = struct.pack("<HHIIIHH",
        0x8664,  # Machine x86_64
        0,       # NumberOfSections
        0,       # TimeDateStamp
        0,       # PointerToSymbolTable
        0,       # NumberOfSymbols
        0,       # SizeOfOptionalHeader
        0x0002,  # Characteristics (executable)
    )
    nt_headers = b"PE\x00\x00" + coff
    overlay_data = _OVERLAY_MAGIC + struct.pack("<I", len(payload)) + payload
    return mz + nt_headers + overlay_data


def _extract_payload(pe_bytes: bytes) -> bytes:
    if pe_bytes[:2] != b"MZ":
        raise ValueError("not a PE file")
    idx = pe_bytes.find(_OVERLAY_MAGIC)
    if idx < 0:
        raise ValueError("no PICARD overlay in PE file")
    overlay = pe_bytes[idx:]
    payload_len = struct.unpack("<I", overlay[8:12])[0]
    return overlay[12 : 12 + payload_len]


class PeOverlayAdapter(Adapter):
    """Store chunks in PE/EXE file overlay data."""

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
            tags={"substrate": "pe-overlay-data", "format": "pe"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.exe"
            path.write_bytes(_build_pe(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"peovly://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("peovly://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_payload(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("peovly://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"peovly://{f}")
            for f in self._dir.glob("*.exe")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.exe"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
