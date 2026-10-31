"""FLV metadata adapter -- stores chunks in FLV onMetaData AMF0 tags.

Writes a minimal FLV file with an onMetaData script tag containing
chunk data in a custom picard key.  Structurally valid FLV.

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

_NAME = "flv-metadata"

_FLV_HEADER = b"FLV\x01\x05\x00\x00\x00\x09\x00\x00\x00\x00"


def _amf0_string(s: str) -> bytes:
    enc = s.encode("utf-8")
    return struct.pack(">H", len(enc)) + enc


def _amf0_ecma_array(items: dict) -> bytes:
    arr = struct.pack(">I", len(items))
    for k, v in items.items():
        arr += _amf0_string(k)
        arr += v
    arr += b"\x00\x00\x09"
    return arr


def _build_flv(payload: bytes) -> bytes:
    payload_str = payload.decode("utf-8")
    amf_name = b"\x02" + _amf0_string("onMetaData")
    amf_data = b"\x08" + _amf0_ecma_array({"picard": b"\x02" + _amf0_string(payload_str)})
    script_body = amf_name + amf_data
    tag_type = b"\x12"
    body_size = struct.pack(">I", len(script_body))[1:]
    timestamp = b"\x00\x00\x00\x00"
    stream_id = b"\x00\x00\x00"
    tag = tag_type + body_size + timestamp + stream_id + script_body
    prev_size = struct.pack(">I", len(tag))
    return _FLV_HEADER + tag + prev_size


def _extract_picard(data: bytes) -> str:
    marker = b"\x00\x06picard\x02"
    idx = data.find(marker)
    if idx < 0:
        raise ValueError("picard key not found in FLV metadata")
    idx += len(marker)
    strlen = struct.unpack(">H", data[idx : idx + 2])[0]
    return data[idx + 2 : idx + 2 + strlen].decode("utf-8")


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


class FlvMetadataAdapter(Adapter):
    """Store chunks in FLV onMetaData AMF0 script tags."""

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
            tags={"substrate": "flv-amf0-metadata", "format": "flv"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            fid = _chunk_fid(encoded_chunk)
            path = self._dir / f"{fid}.flv"
            path.write_bytes(_build_flv(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            loc = json.loads(ref.location)
            path = Path(loc["path"])
            return _extract_picard(path.read_bytes())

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
            for f in self._dir.glob("*.flv")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir()

    async def capacity(self) -> dict:
        files = list(self._dir.glob("*.flv"))
        return {"chunk_count": len(files), "used_bytes": sum(f.stat().st_size for f in files)}
