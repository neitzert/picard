"""
lua-bytecode-name adapter -- stores chunks in Lua bytecode chunk source name field.

Builds a minimal Lua 5.4 bytecode stub. Pure stdlib.
"""
from __future__ import annotations
import asyncio, os, struct, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "lua-bytecode-name"

LUA54_MAGIC = b"\x1bLua"
LUA54_VERSION = 0x54
LUA54_FORMAT = 0
LUAC_DATA = b"\x19\x93\r\n\x1a\n"
LUAC_INT = 0x5678
LUAC_NUM = 370.5


class LuaBytecodeAdapter(Adapter):
    """Store chunks as Lua 5.4 bytecode chunk source name."""

    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 65_535) -> None:
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "bytecode-name", "format": "luac"},
        )

    def _build_luac(self, source_name: str) -> bytes:
        name_bytes = source_name.encode("utf-8")
        header = (
            LUA54_MAGIC
            + bytes([LUA54_VERSION, LUA54_FORMAT])
            + LUAC_DATA
            + struct.pack("<b", 8)
            + struct.pack("<q", LUAC_INT)
            + struct.pack("<d", LUAC_NUM)
        )
        name_size = len(name_bytes) + 1
        if name_size < 0xFF:
            name_field = bytes([name_size]) + name_bytes
        else:
            name_field = bytes([0xFF]) + struct.pack("<Q", name_size) + name_bytes
        stub = struct.pack("<IIII", 0, 1, 1, 0) + b"\x00" * 8
        return header + name_field + stub

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w() -> Path:
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            binary = self._build_luac(encoded_chunk)
            p = self._dir / f"{tok}.luac"
            p.write_bytes(binary)
            return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        data = await asyncio.to_thread(p.read_bytes)
        header_len = 4 + 1 + 1 + 6 + 1 + 8 + 8
        pos = header_len
        if data[pos] == 0xFF:
            pos += 1
            name_size = struct.unpack("<Q", data[pos:pos+8])[0]; pos += 8
        else:
            name_size = data[pos]; pos += 1
        return data[pos:pos + name_size - 1].decode("utf-8")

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
            for f in self._dir.glob("*.luac")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
