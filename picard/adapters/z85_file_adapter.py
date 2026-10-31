"""Z85 (ZeroMQ) encoded chunk file adapter. No external dependencies.

Z85 uses a printable 85-character alphabet, 5 bytes -> 5 chars (denser than base64).
"""
from __future__ import annotations
import asyncio, os, struct, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "z85-file"
_CHARS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ.-:+=^!/*?&<>()[]{{}}@%$#"
_ENC = {i: c for i, c in enumerate(_CHARS)}
_DEC = {c: i for i, c in enumerate(_CHARS)}


def _z85enc(data: bytes) -> str:
    pad = (4 - len(data) % 4) % 4
    padded = data + b"\x00" * pad
    result = []
    for i in range(0, len(padded), 4):
        v = struct.unpack(">I", padded[i:i+4])[0]
        chunk = []
        for _ in range(5):
            chunk.append(_ENC[v % 85])
            v //= 85
        result.extend(reversed(chunk))
    encoded = "".join(result)
    return f"{encoded}|{pad}" if pad else encoded


def _z85dec(text: str) -> bytes:
    text = text.strip()
    pad = 0
    if "|" in text:
        text, pad_str = text.rsplit("|", 1)
        pad = int(pad_str)
    result = bytearray()
    for i in range(0, len(text), 5):
        chunk = text[i:i+5]
        v = 0
        for c in chunk:
            v = v * 85 + _DEC[c]
        result.extend(struct.pack(">I", v))
    return bytes(result[:-pad] if pad else result)


class Z85FileAdapter(Adapter):
    """Store chunks as Z85-encoded files."""
    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 1_048_576) -> None:
        if not storage_dir: storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir); self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes
    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=120, tags={"substrate": "z85-file"})
    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w():
            try:
                from picard.chunker import Chunk; c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception: tok = uuid.uuid4().hex
            p = self._dir / f"{tok}.z85"
            p.write_text(_z85enc(encoded_chunk.encode()), "utf-8"); return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")
    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        return _z85dec(await asyncio.to_thread(p.read_text, "utf-8")).decode()
    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        try: p.unlink(); return True
        except FileNotFoundError: return False
    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{f}")
                for f in self._dir.glob("*.z85") if manifest_id in f.stem]
    async def health_check(self) -> bool: return self._dir.is_dir() and os.access(self._dir, os.W_OK)
