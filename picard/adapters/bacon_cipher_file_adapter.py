"""Baconian cipher encoding adapter. No external dependencies.

Encodes using Francis Bacon's 5-bit cipher: A=AAAAA, B=AAAAB ... Z=BBBBB.
Each byte encoded as two Baconian letters (10 bits).
"""
from __future__ import annotations
import asyncio, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "bacon-cipher-file"
_TABLE = ["AAAAA","AAAAB","AAABA","AAABB","AABAA","AABAB","AABBA","AABBB",
          "ABAAA","ABAAB","ABABA","ABABB","ABBAA","ABBAB","ABBBA","ABBBB",
          "BAAAA","BAAAB","BAABA","BAABB","BABAA","BABAB","BABBA","BABBB",
          "BBAAA","BBAAB","BBABA","BBABB","BBBAA","BBBAB","BBBBA","BBBBB"]
_DEC = {v: i for i, v in enumerate(_TABLE)}


def _enc(data: bytes) -> str:
    result = []
    for b in data:
        result.append(_TABLE[(b >> 3) & 0x1F])
        result.append(_TABLE[b & 0x1F])
    return " ".join(result)


def _dec(text: str) -> bytes:
    words = text.strip().upper().split()
    result = bytearray()
    for i in range(0, len(words), 2):
        hi = _DEC.get(words[i], 0)
        lo = _DEC.get(words[i+1], 0) if i+1 < len(words) else 0
        result.append((hi << 3) | lo)
    return bytes(result)


class BaconCipherFileAdapter(Adapter):
    """Store chunks as Baconian cipher files."""
    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 65536) -> None:
        if not storage_dir: storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir); self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes
    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=120, tags={"substrate": "bacon-cipher-file"})
    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w():
            try:
                from picard.chunker import Chunk; c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception: tok = uuid.uuid4().hex
            p = self._dir / f"{tok}.bacon"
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
                for f in self._dir.glob("*.bacon") if manifest_id in f.stem]
    async def health_check(self) -> bool: return self._dir.is_dir() and os.access(self._dir, os.W_OK)
