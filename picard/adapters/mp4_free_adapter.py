"""MP4 free/skip box adapter -- stores chunks in MP4 free or skip boxes.

Writes a minimal MP4/ISOBMFF file with chunk data in a free box.
The free box is explicitly ignored by all compliant ISO media players.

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

_NAME = "mp4-free"

_FTYP = (
    b"isom"
    + struct.pack(">I", 0x200)
    + b"isom" + b"iso2" + b"mp41"
)


def _box(box_type: bytes, payload: bytes) -> bytes:
    size = 8 + len(payload)
    return struct.pack(">I", size) + box_type + payload


def _build_mp4(payload: bytes) -> bytes:
    ftyp_box = _box(b"ftyp", _FTYP)
    free_box = _box(b"free", payload)
    mdat_box = _box(b"mdat", b"\x00" * 4)
    return ftyp_box + free_box + mdat_box


def _extract_free(data: bytes) -> bytes:
    i = 0
    while i < len(data) - 7:
        size = struct.unpack(">I", data[i : i + 4])[0]
        box_type = data[i + 4 : i + 8]
        if box_type == b"free" and size > 8:
            return data[i + 8 : i + size]
        if size < 8:
            break
        i += size
    raise ValueError("no free box found in MP4")


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


class Mp4FreeAdapter(Adapter):
    """Store chunks in MP4 free boxes."""

    def __init__(self, output_dir: str | Path, *, max_chunk_bytes: int = 1_048_576) -> None:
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
            tags={"substrate": "mp4-free-box", "format": "mp4"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            fid = _chunk_fid(encoded_chunk)
            path = self._dir / f"{fid}.mp4"
            payload = encoded_chunk.encode("utf-8")
            path.write_bytes(_build_mp4(payload))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            loc = json.loads(ref.location)
            path = Path(loc["path"])
            data = path.read_bytes()
            return _extract_free(data).decode("utf-8")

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
            for f in self._dir.glob("*.mp4")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir()

    async def capacity(self) -> dict:
        files = list(self._dir.glob("*.mp4"))
        return {"chunk_count": len(files), "used_bytes": sum(f.stat().st_size for f in files)}
