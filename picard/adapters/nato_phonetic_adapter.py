"""NATO phonetic alphabet encoded chunk file adapter. No external dependencies.

Each hex nibble of the chunk bytes is encoded as a NATO phonetic word.
"""
from __future__ import annotations
import asyncio, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "nato-phonetic-file"

_ENC = {
    "0":"ZERO","1":"ONE","2":"TWO","3":"THREE","4":"FOUR",
    "5":"FIVE","6":"SIX","7":"SEVEN","8":"EIGHT","9":"NINER",
    "A":"ALPHA","B":"BRAVO","C":"CHARLIE","D":"DELTA","E":"ECHO","F":"FOXTROT",
}
_DEC = {v: k for k, v in _ENC.items()}


def _encode(data: bytes) -> str:
    words = []
    for b in data:
        words.append(_ENC[f"{b >> 4:X}"])
        words.append(_ENC[f"{b & 0xF:X}"])
    return " ".join(words)


def _decode(text: str) -> bytes:
    words = text.strip().upper().split()
    if len(words) % 2 != 0:
        raise ValueError("odd number of NATO words")
    result = bytearray()
    for i in range(0, len(words), 2):
        hi = int(_DEC[words[i]], 16)
        lo = int(_DEC[words[i + 1]], 16)
        result.append((hi << 4) | lo)
    return bytes(result)


class NatoPhoneticFileAdapter(Adapter):
    """Store chunks as NATO phonetic alphabet files."""
    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 32768) -> None:
        if not storage_dir: storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir); self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes
    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False,
            rate_limit_per_min=120, tags={"substrate": "nato-phonetic-file"})
    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w():
            try:
                from picard.chunker import Chunk; c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception: tok = uuid.uuid4().hex
            p = self._dir / f"{tok}.nato"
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
                for f in self._dir.glob("*.nato") if manifest_id in f.stem]
    async def health_check(self) -> bool: return self._dir.is_dir() and os.access(self._dir, os.W_OK)
