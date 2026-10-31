"""Hex dump (xxd-style) chunk file adapter. No external dependencies."""
from __future__ import annotations
import asyncio, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "hex-dump-file"


def _encode_hex_dump(data: bytes) -> str:
    lines = []
    for i in range(0, len(data), 16):
        chunk = data[i:i+16]
        hex_part = " ".join(f"{b:02x}" for b in chunk)
        asc_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"{i:08x}: {hex_part:<47}  {asc_part}")
    return "\n".join(lines)


def _decode_hex_dump(text: str) -> bytes:
    out = bytearray()
    for line in text.splitlines():
        if ":" not in line:
            continue
        _, rest = line.split(":", 1)
        # Strip leading whitespace then take up to 47 chars (hex section)
        hex_section = rest.lstrip()
        # Split at double-space separator between hex and ASCII
        if "  " in hex_section:
            hex_part = hex_section.split("  ")[0].strip()
        else:
            hex_part = hex_section[:47].strip()
        if hex_part:
            out.extend(bytes.fromhex(hex_part.replace(" ", "")))
    return bytes(out)


class HexDumpFileAdapter(Adapter):
    """Store chunks as xxd-style hex dump files."""
    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 1_048_576) -> None:
        if not storage_dir: storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir); self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes
    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False,
            rate_limit_per_min=120, tags={"substrate": "hex-dump-file"})
    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w():
            try:
                from picard.chunker import Chunk; c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception: tok = uuid.uuid4().hex
            p = self._dir / f"{tok}.xxd"
            p.write_text(_encode_hex_dump(encoded_chunk.encode()), "utf-8"); return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")
    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        return _decode_hex_dump(await asyncio.to_thread(p.read_text, "utf-8")).decode()
    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        try: p.unlink(); return True
        except FileNotFoundError: return False
    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{f}")
                for f in self._dir.glob("*.xxd") if manifest_id in f.stem]
    async def health_check(self) -> bool: return self._dir.is_dir() and os.access(self._dir, os.W_OK)
