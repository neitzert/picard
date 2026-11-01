"""ELF note section adapter -- stores chunks in ELF .note custom sections.

Each write_chunk creates a minimal valid ELF (64-bit Linux, ET_EXEC)
with chunk data embedded in a NT_GNU_BUILD_ID-style note section using
type 0xC1CAD (PICARD in hex-speak) and name "PICARD".  ELF loaders
ignore unknown note types.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "elf-note"
_API_DOCS_URL  = "https://refspecs.linuxfoundation.org/elf/elf.pdf"
_API_VERSION   = "ELF64"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:fc0ab1227b99e49b"
_AUTH_TYPE     = "none"
_NOTE_NAME = b"PICARD\x00\x00"
_NOTE_TYPE = 0x7CAD


def _align4(n: int) -> int:
    return (n + 3) & ~3


def _build_elf(payload: bytes) -> bytes:
    name_size = len(_NOTE_NAME)
    desc_size = len(payload)
    note_entry = (
        struct.pack("<III", name_size, desc_size, _NOTE_TYPE)
        + _NOTE_NAME
        + payload
        + b"\x00" * (_align4(desc_size) - desc_size)
    )

    note_offset = 0x40 + 0x38
    note_size = len(note_entry)
    file_size = note_offset + note_size

    e_ident = b"\x7fELF\x02\x01\x01\x00" + b"\x00" * 8
    elf_header = (
        e_ident
        + struct.pack("<HHIQQQIHHHHHH",
            2,
            62,
            1,
            0,
            0x40,
            0,
            0,
            0x40,
            0x38,
            1,
            0x40,
            0,
            0,
        )
    )

    phdr = struct.pack("<IIQQQQQQ",
        4,
        4,
        note_offset,
        note_offset,
        note_offset,
        note_size,
        note_size,
        0x8,
    )

    padding = b"\x00" * (note_offset - len(elf_header) - len(phdr))
    return elf_header + phdr + padding + note_entry


def _extract_payload(elf_bytes: bytes) -> bytes:
    if elf_bytes[:4] != b"\x7fELF":
        raise ValueError("not an ELF file")
    phoff = struct.unpack("<Q", elf_bytes[0x20:0x28])[0]
    phentsize = struct.unpack("<H", elf_bytes[0x36:0x38])[0]
    phnum = struct.unpack("<H", elf_bytes[0x38:0x3A])[0]

    for i in range(phnum):
        off = phoff + i * phentsize
        p_type = struct.unpack("<I", elf_bytes[off : off + 4])[0]
        if p_type == 4:
            p_offset = struct.unpack("<Q", elf_bytes[off + 8 : off + 16])[0]
            p_filesz = struct.unpack("<Q", elf_bytes[off + 32 : off + 40])[0]
            note_data = elf_bytes[p_offset : p_offset + p_filesz]
            j = 0
            while j < len(note_data) - 12:
                name_sz = struct.unpack("<I", note_data[j : j + 4])[0]
                desc_sz = struct.unpack("<I", note_data[j + 4 : j + 8])[0]
                n_type = struct.unpack("<I", note_data[j + 8 : j + 12])[0]
                name = note_data[j + 12 : j + 12 + name_sz]
                if n_type == _NOTE_TYPE and name.rstrip(b"\x00") == b"PICARD":
                    desc_start = j + 12 + _align4(name_sz)
                    return note_data[desc_start : desc_start + desc_sz]
                j += 12 + _align4(name_sz) + _align4(desc_sz)

    raise ValueError("no PICARD note section found in ELF")


class ElfNoteAdapter(Adapter):
    """Store chunks in ELF note sections (type 0x7CAD, name PICARD)."""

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
            tags={"substrate": "elf-note-section", "format": "elf"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.elf"
            path.write_bytes(_build_elf(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"elfnote://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("elfnote://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_payload(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("elfnote://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"elfnote://{f}")
            for f in self._dir.glob("*.elf")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.elf"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
