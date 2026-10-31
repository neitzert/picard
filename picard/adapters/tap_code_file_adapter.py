"""Tap code encoding adapter. No external dependencies.

Encodes each byte as two tap numbers (row, col) in a 6x6 grid (0-35 covers
ASCII printables), separator "|", groups separated by space.
"""
from __future__ import annotations
import asyncio, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "tap-code-file"


def _enc(data: bytes) -> str:
    parts = []
    for b in data:
        row, col = divmod(b, 10)
        parts.append(f"{row+1}|{col+1}")
    return " ".join(parts)


def _dec(text: str) -> bytes:
    result = bytearray()
    for tok in text.strip().split():
        r, c = tok.split("|")
        result.append((int(r)-1) * 10 + (int(c)-1))
    return bytes(result)


class TapCodeFileAdapter(Adapter):
    """Store chunks as tap code files."""
    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 65536) -> None:
        if not storage_dir: storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir); self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes
    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=120, tags={"substrate": "tap-code-file"})
    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w():
            try:
                from picard.chunker import Chunk; c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception: tok = uuid.uuid4().hex
            p = self._dir / f"{tok}.tap"
            p.write_text(_enc(encoded_chunk.encode()), "utf-8"); return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")
    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        return _dec(await asyncio.to_thread(p.read_text, "utf-8")).decode()
    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        try: p.unlink(); return True
        except FileNotFoundError: return False
    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{f}")
                for f in self._dir.glob("*.tap") if manifest_id in f.stem]
    async def health_check(self) -> bool: return self._dir.is_dir() and os.access(self._dir, os.W_OK)
