"""UUencoded chunk file adapter. No external dependencies.

Implements UUencoding inline (the stdlib uu module is deprecated since Python
3.11 and removed in 3.13). Produces standard Unix UUencoded output.
"""
from __future__ import annotations
import asyncio, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "uu-encoded-file"


def _uu_encode(data: bytes, name: str = "chunk") -> str:
    lines = [f"begin 644 {name}"]
    i = 0
    while i < len(data):
        block = data[i:i+45]
        n = len(block)
        # Encode length byte
        enc = chr(n + 32)
        for j in range(0, n, 3):
            triple = block[j:j+3]
            b0 = triple[0] if len(triple) > 0 else 0
            b1 = triple[1] if len(triple) > 1 else 0
            b2 = triple[2] if len(triple) > 2 else 0
            enc += chr(((b0 >> 2) & 0x3F) + 32)
            enc += chr((((b0 << 4) | (b1 >> 4)) & 0x3F) + 32)
            enc += chr((((b1 << 2) | (b2 >> 6)) & 0x3F) + 32)
            enc += chr((b2 & 0x3F) + 32)
        # Replace space (ASCII 32 = encoded 0) with backtick for portability
        enc = enc.replace(" ", "`")
        lines.append(enc)
        i += 45
    lines.append("`")
    lines.append("end")
    return "\n".join(lines) + "\n"


def _uu_decode(text: str) -> bytes:
    out = bytearray()
    in_data = False
    for line in text.splitlines():
        if line.startswith("begin "):
            in_data = True
            continue
        if not in_data:
            continue
        if line in ("`", "end", ""):
            break
        # Replace backtick with space
        line = line.replace("`", " ")
        n = (ord(line[0]) - 32) & 0x3F
        pos = 1
        decoded = bytearray()
        while len(decoded) < n:
            c0 = (ord(line[pos]) - 32) & 0x3F if pos < len(line) else 0
            c1 = (ord(line[pos+1]) - 32) & 0x3F if pos+1 < len(line) else 0
            c2 = (ord(line[pos+2]) - 32) & 0x3F if pos+2 < len(line) else 0
            c3 = (ord(line[pos+3]) - 32) & 0x3F if pos+3 < len(line) else 0
            decoded.append((c0 << 2) | (c1 >> 4))
            decoded.append(((c1 << 4) | (c2 >> 2)) & 0xFF)
            decoded.append(((c2 << 6) | c3) & 0xFF)
            pos += 4
        out.extend(decoded[:n])
    return bytes(out)


class UuEncodedFileAdapter(Adapter):
    """Store chunks as UUencoded files."""
    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 1_048_576) -> None:
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False,
            rate_limit_per_min=120, tags={"substrate": "uu-encoded-file"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w():
            try:
                from picard.chunker import Chunk; c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception: tok = uuid.uuid4().hex
            p = self._dir / f"{tok}.uu"
            p.write_text(_uu_encode(encoded_chunk.encode("utf-8"), tok), "utf-8")
            return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        return _uu_decode(await asyncio.to_thread(p.read_text, "utf-8")).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        try: p.unlink(); return True
        except FileNotFoundError: return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{f}")
                for f in self._dir.glob("*.uu") if manifest_id in f.stem]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
