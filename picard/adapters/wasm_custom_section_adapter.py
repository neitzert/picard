"""
wasm-custom-section adapter -- stores chunks in WebAssembly custom sections.

Builds a minimal WASM module with a .picard custom section. Pure stdlib + struct.
"""
from __future__ import annotations
import asyncio, os, struct, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "wasm-custom-section"

WASM_MAGIC = b"\x00asm"
WASM_VERSION = b"\x01\x00\x00\x00"
SECTION_CUSTOM = 0


def _uleb128(n: int) -> bytes:
    out = []
    while True:
        byte = n & 0x7F
        n >>= 7
        if n:
            byte |= 0x80
        out.append(byte)
        if not n:
            break
    return bytes(out)


class WasmCustomSectionAdapter(Adapter):
    """Store chunks in a WebAssembly custom section named 'picard'."""

    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 65_536) -> None:
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=120,
            tags={"substrate": "wasm-section", "format": "wasm"},
        )

    def _build_wasm(self, payload: bytes) -> bytes:
        name = b"picard"
        name_bytes = _uleb128(len(name)) + name
        section_content = name_bytes + payload
        section = bytes([SECTION_CUSTOM]) + _uleb128(len(section_content)) + section_content
        return WASM_MAGIC + WASM_VERSION + section

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w() -> Path:
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            payload = encoded_chunk.encode("utf-8")
            binary = self._build_wasm(payload)
            p = self._dir / f"{tok}.wasm"
            p.write_bytes(binary)
            return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        data = await asyncio.to_thread(p.read_bytes)
        pos = 8
        while pos < len(data):
            section_id = data[pos]; pos += 1
            size, n = 0, 0
            while True:
                b = data[pos]; pos += 1
                size |= (b & 0x7F) << n; n += 7
                if not (b & 0x80):
                    break
            if section_id == SECTION_CUSTOM:
                start = pos
                name_len, k = 0, 0
                while True:
                    b = data[pos]; pos += 1
                    name_len |= (b & 0x7F) << k; k += 7
                    if not (b & 0x80):
                        break
                name = data[pos:pos + name_len]; pos += name_len
                payload = data[pos:start + size]
                return payload.decode("utf-8")
            pos += size
        raise ValueError(f"no picard custom section in {p}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        try:
            p.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{f}")
            for f in self._dir.glob("*.wasm")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
