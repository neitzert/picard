"""Opus comment adapter -- stores chunks in Opus COMMENT header fields.

Writes a minimal Ogg Opus file with chunk data in a PICARD= VorbisComment
field in the OpusTags header packet.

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

_NAME = "opus-comment"


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


def _ogg_crc(data: bytes) -> int:
    crc_lookup = []
    for i in range(256):
        r = i << 24
        for _ in range(8):
            r = (r << 1) ^ (0x04c11db7 if r & 0x80000000 else 0)
        crc_lookup.append(r & 0xFFFFFFFF)
    crc = 0
    for byte in data:
        crc = ((crc << 8) ^ crc_lookup[((crc >> 24) ^ byte) & 0xFF]) & 0xFFFFFFFF
    return crc


def _ogg_page(serial: int, seq: int, granule: int, flags: int, packets: list) -> bytes:
    body = b"".join(packets)
    lacing = []
    remaining = len(body)
    while remaining > 0:
        seg = min(255, remaining)
        lacing.append(seg)
        remaining -= seg
        if seg < 255:
            break
    header_wo_crc = (
        b"OggS"
        + b"\x00"
        + bytes([flags])
        + struct.pack("<q", granule)
        + struct.pack("<I", serial)
        + struct.pack("<I", seq)
        + b"\x00\x00\x00\x00"
        + bytes([len(lacing)])
        + bytes(lacing)
    )
    page = header_wo_crc + body
    crc = _ogg_crc(page)
    return page[:22] + struct.pack("<I", crc) + page[26:]


def _make_minimal_opus(output_path: Path) -> None:
    serial = 0x12345678
    opus_head = b"OpusHead\x01\x01\xb8\x01\x80\xbb\x00\x00\x00\x00\x00"
    opus_tags = b"OpusTags\x00\x00\x00\x00\x00\x00\x00\x00\x00"
    audio = b"\xfc\xff\xfe"
    page0 = _ogg_page(serial, 0, 0, 0x02, [opus_head])
    page1 = _ogg_page(serial, 1, 0, 0x00, [opus_tags])
    page2 = _ogg_page(serial, 2, 960, 0x04, [audio])
    output_path.write_bytes(page0 + page1 + page2)


class OpusCommentAdapter(Adapter):
    """Store chunks in Opus OpusTags VorbisComment fields."""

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
            tags={"substrate": "opus-comment-header", "format": "opus"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            from mutagen.oggopus import OggOpus
            fid = _chunk_fid(encoded_chunk)
            path = self._dir / f"{fid}.opus"
            _make_minimal_opus(path)
            tags = OggOpus(str(path))
            tags["picard"] = [encoded_chunk]
            tags.save()
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            from mutagen.oggopus import OggOpus
            loc = json.loads(ref.location)
            path = Path(loc["path"])
            tags = OggOpus(str(path))
            items = tags.get("picard", [])
            if not items:
                raise KeyError("picard tag not found in Opus file")
            return items[0]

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
            for f in self._dir.glob("*.opus")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        try:
            from mutagen.oggopus import OggOpus
            return self._dir.is_dir()
        except ImportError:
            return False

    async def capacity(self) -> dict:
        files = list(self._dir.glob("*.opus"))
        return {"chunk_count": len(files), "used_bytes": sum(f.stat().st_size for f in files)}
