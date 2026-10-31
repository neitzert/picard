"""AIFF ANNO chunk adapter -- stores chunks in AIFF ANNO (annotation) chunks.

Writes a minimal valid AIFF file with chunk data in the ANNO chunk.
AIFF ANNO chunks are pure text metadata; audio players ignore them.

No external dependencies (stdlib struct).
"""

from __future__ import annotations

import asyncio
import json
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "aiff-anno"


def _iff_chunk(chunk_id: bytes, data: bytes) -> bytes:
    size = len(data)
    padded = data + (b"\x00" if size % 2 else b"")
    return chunk_id + struct.pack(">I", size) + padded


def _build_aiff(payload: bytes) -> bytes:
    comm_data = struct.pack(">hIh", 1, 0, 16) + b"\x40\x0e\xac\x44\x00\x00\x00\x00\x00\x00"
    comm_chunk = _iff_chunk(b"COMM", comm_data)
    anno_chunk = _iff_chunk(b"ANNO", payload)
    ssnd_data = struct.pack(">II", 0, 0) + b"\x00"
    ssnd_chunk = _iff_chunk(b"SSND", ssnd_data)
    form_body = b"AIFF" + comm_chunk + anno_chunk + ssnd_chunk
    return _iff_chunk(b"FORM", form_body)


def _extract_anno(data: bytes) -> bytes:
    i = 0
    if data[:4] == b"FORM":
        i = 12
    while i < len(data) - 7:
        chunk_id = data[i : i + 4]
        size = struct.unpack(">I", data[i + 4 : i + 8])[0]
        if chunk_id == b"ANNO":
            return data[i + 8 : i + 8 + size]
        i += 8 + size + (size % 2)
    raise ValueError("ANNO chunk not found in AIFF")


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


class AiffAnnoAdapter(Adapter):
    """Store chunks in AIFF ANNO annotation chunks."""

    def __init__(self, output_dir: str | Path, *, max_chunk_bytes: int = 65_536) -> None:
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
            tags={"substrate": "aiff-anno-chunk", "format": "aiff"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            fid = _chunk_fid(encoded_chunk)
            path = self._dir / f"{fid}.aiff"
            path.write_bytes(_build_aiff(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            loc = json.loads(ref.location)
            path = Path(loc["path"])
            return _extract_anno(path.read_bytes()).decode("utf-8")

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
            for f in self._dir.glob("*.aiff")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir()

    async def capacity(self) -> dict:
        files = list(self._dir.glob("*.aiff"))
        return {"chunk_count": len(files), "used_bytes": sum(f.stat().st_size for f in files)}
