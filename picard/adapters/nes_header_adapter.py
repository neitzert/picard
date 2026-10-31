"""NES ROM header adapter -- stores chunks in iNES header PRG-ROM area.

The iNES ROM header is 16 bytes with 5 reserved zero bytes (11-15).
Each carrier is a minimal valid iNES stub; chunk data is base64-encoded
into the PRG-ROM block (16KB), which is otherwise zeroed.

No external dependencies (stdlib).
"""

from __future__ import annotations

import asyncio
import base64
import json
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "nes-header"

_INES_MAGIC = b"NES\x1a"
_PRG_SIZE = 16384


def _build_ines(payload: bytes) -> bytes:
    b64 = base64.b64encode(payload)
    header = _INES_MAGIC + bytes([1, 0, 0, 0, 0, 0, 0, 0xAD, 0, 0, 0, 0])
    assert len(header) == 16
    prg = b64 + b"\x00" * (_PRG_SIZE - len(b64))
    return header + prg[:_PRG_SIZE]


def _extract_payload(data: bytes) -> bytes:
    if data[:4] != _INES_MAGIC:
        raise ValueError("not an iNES file")
    prg_data = data[16 : 16 + _PRG_SIZE]
    end = prg_data.find(b"\x00")
    b64 = prg_data[:end] if end >= 0 else prg_data
    return base64.b64decode(b64)


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


class NesHeaderAdapter(Adapter):
    """Store chunks in iNES ROM header / PRG-ROM area."""

    def __init__(self, output_dir: str | Path, *, max_chunk_bytes: int = 12_000) -> None:
        self._dir = Path(output_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=120,
            tags={"substrate": "ines-header-prg", "format": "nes"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            fid = _chunk_fid(encoded_chunk)
            path = self._dir / f"{fid}.nes"
            path.write_bytes(_build_ines(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            loc = json.loads(ref.location)
            path = Path(loc["path"])
            return _extract_payload(path.read_bytes()).decode("utf-8")

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        path = Path(loc["path"])
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)}))
            for f in self._dir.glob("*.nes")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir()

    async def capacity(self) -> dict:
        files = list(self._dir.glob("*.nes"))
        return {"chunk_count": len(files), "used_bytes": sum(f.stat().st_size for f in files)}
