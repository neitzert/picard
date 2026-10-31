"""Braille Unicode pattern encoding adapter. No external dependencies.

Encodes 6 bits per Braille character using Unicode Braille block (U+2800-U+283F).
"""
from __future__ import annotations
import asyncio, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "braille-unicode-file"
_BASE = 0x2800


def _encode(data: bytes) -> str:
    bits = int.from_bytes(data, "big")
    nbits = len(data) * 8
    pad = (6 - nbits % 6) % 6
    bits <<= pad
    nbits += pad
    chars = []
    for i in range(nbits // 6 - 1, -1, -1):
        chars.append(chr(_BASE + ((bits >> (i * 6)) & 0x3F)))
    return "".join(chars)


def _decode(text: str) -> bytes:
    bits = 0
    nbits = 0
    for ch in text:
        val = ord(ch) - _BASE
        if 0 <= val < 64:
            bits = (bits << 6) | val
            nbits += 6
    nbytes = nbits // 8
    extra = nbits % 8
    if extra:
        bits >>= extra
    return bits.to_bytes(nbytes, "big")


class BrailleUnicodeFileAdapter(Adapter):
    """Store chunks as Braille Unicode pattern files."""
    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 1_048_576) -> None:
        if not storage_dir: storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir); self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes
    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False,
            rate_limit_per_min=120, tags={"substrate": "braille-unicode-file"})
    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w():
            try:
                from picard.chunker import Chunk; c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception: tok = uuid.uuid4().hex
            p = self._dir / f"{tok}.braille"
            p.write_text(_encode(encoded_chunk.encode("utf-8")), "utf-8"); return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")
    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        return _decode(await asyncio.to_thread(p.read_text, "utf-8")).decode("utf-8")
    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        try: p.unlink(); return True
        except FileNotFoundError: return False
    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{f}")
                for f in self._dir.glob("*.braille") if manifest_id in f.stem]
    async def health_check(self) -> bool: return self._dir.is_dir() and os.access(self._dir, os.W_OK)
