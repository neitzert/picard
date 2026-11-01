"""MP4 udta box adapter -- stores chunks in MP4 user data boxes.

Each write_chunk creates a minimal valid MP4 file (empty video track)
with chunk data embedded in a custom 'udta' (user data) box.  The box
contains a 'PICD' sub-box with the raw payload.  Any MP4 parser ignores
unknown udta sub-boxes.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "mp4-udta"
_API_DOCS_URL  = "https://www.iso.org/standard/83102.html"
_API_VERSION   = "ISO 14496-12"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _box(name: bytes, data: bytes) -> bytes:
    size = 8 + len(data)
    return struct.pack(">I", size) + name + data


def _build_mp4(payload: bytes) -> bytes:
    ftyp = _box(b"ftyp", b"isom\x00\x00\x02\x00isom" + b"iso2mp41")

    picd_box = _box(b"PICD", payload)
    udta = _box(b"udta", picd_box)

    mvhd_data = struct.pack(">IIIII", 0, 0, 0, 1000, 0)
    mvhd_data += struct.pack(">I", 0x00010000)  # rate 1.0
    mvhd_data += struct.pack(">H", 0x0100)       # volume 1.0
    mvhd_data += b"\x00" * 10                    # reserved
    mvhd_data += b"\x00\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00@\x00\x00\x00"  # matrix
    mvhd_data += b"\x00" * 24                    # pre_defined
    mvhd_data += struct.pack(">I", 2)            # next_track_ID
    mvhd = _box(b"mvhd", mvhd_data)

    moov = _box(b"moov", mvhd + udta)
    mdat = _box(b"mdat", b"")
    return ftyp + moov + mdat


def _extract_payload(mp4_bytes: bytes) -> bytes:
    i = 0
    while i < len(mp4_bytes) - 8:
        box_size = struct.unpack(">I", mp4_bytes[i : i + 4])[0]
        box_name = mp4_bytes[i + 4 : i + 8]
        if box_size < 8:
            break
        box_data = mp4_bytes[i + 8 : i + box_size]
        if box_name == b"moov":
            j = 0
            while j < len(box_data) - 8:
                inner_size = struct.unpack(">I", box_data[j : j + 4])[0]
                inner_name = box_data[j + 4 : j + 8]
                inner_data = box_data[j + 8 : j + inner_size]
                if inner_name == b"udta":
                    k = 0
                    while k < len(inner_data) - 8:
                        sub_size = struct.unpack(">I", inner_data[k : k + 4])[0]
                        sub_name = inner_data[k + 4 : k + 8]
                        if sub_name == b"PICD":
                            return inner_data[k + 8 : k + sub_size]
                        k += sub_size
                j += inner_size
        i += box_size
    raise ValueError("no PICD udta sub-box found in MP4")


class Mp4UdtaAdapter(Adapter):
    """Store chunks in MP4 udta PICD sub-boxes."""

    def __init__(
        self,
        output_dir: str | Path,
        *,
        max_chunk_bytes: int = 1_048_576,
    ) -> None:
        self._dir = Path(output_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=True,
            rate_limit_per_min=120,
            tags={"substrate": "mp4-udta-box", "format": "mp4"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.mp4"
            path.write_bytes(_build_mp4(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"mp4udta://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("mp4udta://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_payload(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("mp4udta://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"mp4udta://{f}")
            for f in self._dir.glob("*.mp4")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.mp4"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
