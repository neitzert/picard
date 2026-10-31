"""
cpio-pad adapter -- stores chunks in CPIO archive newc-format namesize padding.

Uses a fake filename that encodes the chunk. Pure stdlib.
"""
from __future__ import annotations
import asyncio, os, struct, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "cpio-pad"
_NEWC_MAGIC = b"070701"


def _pad4(n: int) -> int:
    return (4 - n % 4) % 4


class CpioPadAdapter(Adapter):
    """Store chunks as CPIO archive entry filename (picard:<chunk>)."""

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
            tags={"substrate": "archive-filename", "format": "cpio"},
        )

    def _build_cpio(self, filename: str) -> bytes:
        fname = filename.encode("utf-8") + b"\x00"
        namesize = len(fname)
        header = _NEWC_MAGIC + (
            b"%08X" * 13 % (
                0, 0, 0o100644, 0, 0, 1, 0, 0, 0, 0, 0, namesize, 0,
            )
        )
        pad_after_name = _pad4(len(header) + namesize)
        trailer_name = b"TRAILER!!!\x00"
        trailer_header = _NEWC_MAGIC + (
            b"%08X" * 13 % (
                0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, len(trailer_name), 0,
            )
        )
        trailer_pad = _pad4(len(trailer_header) + len(trailer_name))
        return (
            header + fname + b"\x00" * pad_after_name
            + trailer_header + trailer_name + b"\x00" * trailer_pad
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w() -> Path:
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            filename = f"picard:{tok}:{encoded_chunk}"
            binary = self._build_cpio(filename)
            p = self._dir / f"{tok}.cpio"
            p.write_bytes(binary)
            return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        data = await asyncio.to_thread(p.read_bytes)
        pos = 6
        namesize = int(data[pos + 94:pos + 102], 16)
        fname_start = pos + 110
        fname = data[fname_start:fname_start + namesize - 1].decode("utf-8")
        if fname.startswith("picard:") and fname.count(":") >= 2:
            return fname.split(":", 2)[2]
        raise ValueError(f"no picard filename in {p}")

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
            for f in self._dir.glob("*.cpio")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
