"""WebAssembly custom section adapter -- stores chunks in WASM custom sections.

Each write_chunk creates a minimal valid WASM module with chunk data
embedded in a custom section named "picard".  Custom sections are
explicitly designed for tooling metadata; any WASM runtime ignores them.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "wasm-custom-section"
_WASM_MAGIC = b"\x00asm\x01\x00\x00\x00"
_SECTION_NAME = b"picard"


def _leb128u(n: int) -> bytes:
    out = bytearray()
    while True:
        byte = n & 0x7F
        n >>= 7
        if n:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            break
    return bytes(out)


def _build_wasm(payload: bytes) -> bytes:
    name_enc = _leb128u(len(_SECTION_NAME)) + _SECTION_NAME
    section_content = name_enc + payload
    custom_section = bytes([0x00]) + _leb128u(len(section_content)) + section_content
    return _WASM_MAGIC + custom_section


def _extract_payload(wasm_bytes: bytes) -> bytes:
    if wasm_bytes[:8] != _WASM_MAGIC:
        raise ValueError("not a WASM module")
    i = 8
    while i < len(wasm_bytes):
        section_id = wasm_bytes[i]
        i += 1
        size = 0
        shift = 0
        while True:
            b = wasm_bytes[i]
            i += 1
            size |= (b & 0x7F) << shift
            shift += 7
            if not (b & 0x80):
                break
        section_start = i
        if section_id == 0x00:
            name_len = 0
            shift2 = 0
            while True:
                b = wasm_bytes[i]
                i += 1
                name_len |= (b & 0x7F) << shift2
                shift2 += 7
                if not (b & 0x80):
                    break
            name = wasm_bytes[i : i + name_len]
            if name == _SECTION_NAME:
                return wasm_bytes[i + name_len : section_start + size]
            i = section_start + size
        else:
            i = section_start + size
    raise ValueError("no picard custom section found in WASM")


class WasmCustomSectionAdapter(Adapter):
    """Store chunks in WebAssembly custom sections named 'picard'."""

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
            tags={"substrate": "wasm-custom-section", "format": "wasm"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.wasm"
            path.write_bytes(_build_wasm(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"wasmcs://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("wasmcs://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_payload(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("wasmcs://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"wasmcs://{f}")
            for f in self._dir.glob("*.wasm")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.wasm"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
