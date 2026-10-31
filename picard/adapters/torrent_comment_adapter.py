"""Torrent comment adapter -- stores chunks in .torrent file comment fields.

Writes a minimal bencoded .torrent file with chunk data in the comment key.
All torrent clients display or ignore the comment field.

No external dependencies (stdlib only).
"""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "torrent-comment"


def _bencode(obj) -> bytes:
    if isinstance(obj, int):
        return f"i{obj}e".encode()
    if isinstance(obj, bytes):
        return f"{len(obj)}:".encode() + obj
    if isinstance(obj, str):
        enc = obj.encode("utf-8")
        return f"{len(enc)}:".encode() + enc
    if isinstance(obj, list):
        return b"l" + b"".join(_bencode(i) for i in obj) + b"e"
    if isinstance(obj, dict):
        items = sorted(obj.items(), key=lambda kv: kv[0] if isinstance(kv[0], bytes) else kv[0].encode())
        return b"d" + b"".join(_bencode(k) + _bencode(v) for k, v in items) + b"e"
    raise TypeError(f"cannot bencode {type(obj)!r}")


def _bdecode_inner(data: bytes, idx: int):
    ch = data[idx : idx + 1]
    if ch == b"i":
        end = data.index(b"e", idx + 1)
        return int(data[idx + 1 : end]), end + 1
    if ch == b"l":
        idx += 1
        items = []
        while data[idx : idx + 1] != b"e":
            val, idx = _bdecode_inner(data, idx)
            items.append(val)
        return items, idx + 1
    if ch == b"d":
        idx += 1
        d = {}
        while data[idx : idx + 1] != b"e":
            k, idx = _bdecode_inner(data, idx)
            v, idx = _bdecode_inner(data, idx)
            d[k] = v
        return d, idx + 1
    colon = data.index(b":", idx)
    length = int(data[idx:colon])
    start = colon + 1
    return data[start : start + length], start + length


def _bdecode(data: bytes):
    val, _ = _bdecode_inner(data, 0)
    return val


def _build_torrent(comment: str) -> bytes:
    meta = {
        "comment": comment,
        "created by": "picard",
        "info": {
            "length": 1,
            "name": "picard.dat",
            "piece length": 262144,
            "pieces": b"\x00" * 20,
        },
    }
    return _bencode(meta)


def _extract_comment(data: bytes) -> str:
    meta = _bdecode(data)
    val = meta.get(b"comment", meta.get("comment", None))
    if val is None:
        raise KeyError("no comment field in torrent")
    return val.decode("utf-8") if isinstance(val, bytes) else val


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


class TorrentCommentAdapter(Adapter):
    """Store chunks in .torrent file comment fields."""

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
            tags={"substrate": "torrent-comment", "format": "torrent"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            fid = _chunk_fid(encoded_chunk)
            path = self._dir / f"{fid}.torrent"
            path.write_bytes(_build_torrent(encoded_chunk))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            loc = json.loads(ref.location)
            path = Path(loc["path"])
            return _extract_comment(path.read_bytes())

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
            for f in self._dir.glob("*.torrent")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir()

    async def capacity(self) -> dict:
        files = list(self._dir.glob("*.torrent"))
        return {"chunk_count": len(files), "used_bytes": sum(f.stat().st_size for f in files)}
