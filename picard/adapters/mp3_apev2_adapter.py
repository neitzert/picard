"""MP3 APEv2 tag adapter -- stores chunks in APEv2 tag items appended to MP3.

APEv2 tags can be appended to any file.  A picard item holds the chunk.
Readers that do not understand APEv2 just ignore the trailing bytes.

Requires: mutagen
"""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "mp3-apev2"

_SILENCE_MP3 = (
    b"\xff\xfb\x90\x00"
    + b"\x00" * 413
)


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


class Mp3Apev2Adapter(Adapter):
    """Store chunks in APEv2 tag items appended to MP3 files."""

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
            tags={"substrate": "mp3-apev2-tag", "format": "mp3"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            from mutagen.apev2 import APEv2
            fid = _chunk_fid(encoded_chunk)
            path = self._dir / f"{fid}.mp3"
            path.write_bytes(_SILENCE_MP3)
            tags = APEv2()
            tags["picard"] = encoded_chunk
            tags.save(str(path))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            from mutagen.apev2 import APEv2
            loc = json.loads(ref.location)
            path = Path(loc["path"])
            tags = APEv2(str(path))
            return str(tags["picard"])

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
            for f in self._dir.glob("*.mp3")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        try:
            from mutagen.apev2 import APEv2
            return self._dir.is_dir()
        except ImportError:
            return False

    async def capacity(self) -> dict:
        files = list(self._dir.glob("*.mp3"))
        return {"chunk_count": len(files), "used_bytes": sum(f.stat().st_size for f in files)}
