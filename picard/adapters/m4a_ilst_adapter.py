"""M4A iTunes ilst adapter -- stores chunks in iTunes freeform atom ---- tags.

Writes a minimal M4A/ISOBMFF file with a valid moov box so mutagen can
open it, then injects chunk data into the ---- (freeform) ilst atom.

Requires: mutagen
"""

from __future__ import annotations

import asyncio
import json
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "m4a-ilst"


def _box(box_type: bytes, payload: bytes) -> bytes:
    size = 8 + len(payload)
    return struct.pack(">I", size) + box_type + payload


def _fullbox(box_type: bytes, version: int, flags: int, payload: bytes) -> bytes:
    header = struct.pack(">BBB", version, (flags >> 16) & 0xFF, (flags >> 8) & 0xFF) + bytes([flags & 0xFF])
    return _box(box_type, header + payload)


def _build_minimal_m4a() -> bytes:
    # ftyp
    ftyp = _box(b"ftyp", b"M4A " + struct.pack(">I", 0) + b"M4A " + b"isom" + b"iso2")
    # mdat (empty)
    mdat = _box(b"mdat", b"")
    # moov > mvhd, trak, udta
    mvhd = _fullbox(b"mvhd", 0, 0,
        struct.pack(">IIIII", 0, 0, 1000, 0, 0) +  # ctime, mtime, timescale, duration
        struct.pack(">II", 0x00010000, 0x0100) +  # rate, volume
        b"\x00" * 10 +  # reserved
        # matrix (identity)
        struct.pack(">9I", 0x00010000, 0, 0, 0, 0x00010000, 0, 0, 0, 0x40000000) +
        b"\x00" * 24 +  # pre-defined
        struct.pack(">I", 2)  # next-track-id
    )
    # minimal trak > tkhd
    tkhd = _fullbox(b"tkhd", 0, 3,
        struct.pack(">IIIII", 0, 0, 1, 0, 0) +  # ctime, mtime, track-id, reserved, duration
        b"\x00" * 8 +  # reserved
        struct.pack(">HH", 0, 0) +  # layer, alt-group
        struct.pack(">HH", 0x0100, 0) +  # volume, reserved
        struct.pack(">9I", 0x00010000, 0, 0, 0, 0x00010000, 0, 0, 0, 0x40000000) +  # matrix
        struct.pack(">II", 0, 0)  # width, height
    )
    # mdia > mdhd, hdlr, minf > smhd, dinf, stbl
    mdhd = _fullbox(b"mdhd", 0, 0,
        struct.pack(">IIIII", 0, 0, 44100, 0, 0) + b"\x00\x00"
    )
    hdlr = _fullbox(b"hdlr", 0, 0,
        struct.pack(">I", 0) + b"soun" + struct.pack(">III", 0, 0, 0) + b"SoundHandler\x00"
    )
    smhd = _fullbox(b"smhd", 0, 0, struct.pack(">HH", 0, 0))
    dref_entry = _fullbox(b"url ", 0, 1, b"")
    dref = _fullbox(b"dref", 0, 0, struct.pack(">I", 1) + dref_entry)
    dinf = _box(b"dinf", dref)
    # stbl with empty stsd/stts/stsc/stsz/stco
    stsd = _fullbox(b"stsd", 0, 0, struct.pack(">I", 0))
    stts = _fullbox(b"stts", 0, 0, struct.pack(">I", 0))
    stsc = _fullbox(b"stsc", 0, 0, struct.pack(">I", 0))
    stsz = _fullbox(b"stsz", 0, 0, struct.pack(">II", 0, 0))
    stco = _fullbox(b"stco", 0, 0, struct.pack(">I", 0))
    stbl = _box(b"stbl", stsd + stts + stsc + stsz + stco)
    minf = _box(b"minf", smhd + dinf + stbl)
    mdia = _box(b"mdia", mdhd + hdlr + minf)
    trak = _box(b"trak", tkhd + mdia)
    moov = _box(b"moov", mvhd + trak)
    return ftyp + mdat + moov


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


class M4aIlstAdapter(Adapter):
    """Store chunks in M4A iTunes freeform ilst atoms."""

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
            tags={"substrate": "m4a-itunes-freeform", "format": "m4a"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            from mutagen.mp4 import MP4, MP4FreeForm
            fid = _chunk_fid(encoded_chunk)
            path = self._dir / f"{fid}.m4a"
            path.write_bytes(_build_minimal_m4a())
            tags = MP4(str(path))
            tags["----:com.apple.iTunes:picard"] = [
                MP4FreeForm(encoded_chunk.encode("utf-8"))
            ]
            tags.save()
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            from mutagen.mp4 import MP4
            loc = json.loads(ref.location)
            path = Path(loc["path"])
            tags = MP4(str(path))
            items = tags.get("----:com.apple.iTunes:picard", [])
            if not items:
                raise KeyError("picard atom not found in M4A ilst")
            return bytes(items[0]).decode("utf-8")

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
            for f in self._dir.glob("*.m4a")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        try:
            from mutagen.mp4 import MP4
            return self._dir.is_dir()
        except ImportError:
            return False

    async def capacity(self) -> dict:
        files = list(self._dir.glob("*.m4a"))
        return {"chunk_count": len(files), "used_bytes": sum(f.stat().st_size for f in files)}
