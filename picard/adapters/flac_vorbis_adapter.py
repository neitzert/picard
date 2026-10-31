"""FLAC Vorbis comment adapter -- stores chunks in FLAC Vorbis comment blocks.

Each write_chunk creates a minimal valid FLAC file with chunk data
embedded as a PICARD=<encoded_chunk> Vorbis comment field.

Requires: mutagen
"""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "flac-vorbis"
_TAG_KEY = "PICARD"

_FLAC_SILENCE = bytes([
    0x66, 0x4C, 0x61, 0x43,
    0x80,
    0x00, 0x00, 0x22,
    0x00, 0x00, 0x12,
    0x00, 0x00, 0x12,
    0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00,
    0x00, 0xAC, 0x44,
    0x02,
    0x00, 0x00, 0x00, 0x01,
    0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00,
    0xD4, 0x1D, 0x8C, 0xD9,
    0x8F, 0x00, 0xB2, 0x04,
    0xE9, 0x80, 0x09, 0x98,
    0xEC, 0xF8, 0x42, 0x7E,
])


class FlacVorbisAdapter(Adapter):
    """Store chunks in FLAC Vorbis comment PICARD fields."""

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
            rate_limit_per_min=60,
            tags={"requires": "mutagen", "substrate": "flac-vorbis-comment", "format": "flac"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from mutagen.flac import FLAC, Picture
            except ImportError as e:
                raise ImportError("mutagen required: pip install mutagen") from e
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.flac"
            path.write_bytes(_FLAC_SILENCE)
            audio = FLAC(str(path))
            audio[_TAG_KEY] = [encoded_chunk]
            audio.save()
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"flacvbis://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            from mutagen.flac import FLAC
            path = Path(ref.location.removeprefix("flacvbis://"))
            audio = FLAC(str(path))
            values = audio.get(_TAG_KEY)
            if not values:
                raise KeyError(f"no {_TAG_KEY} tag in {path}")
            return values[0]

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("flacvbis://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"flacvbis://{f}")
            for f in self._dir.glob("*.flac")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        try:
            import mutagen.flac  # noqa: F401
            import os
            return self._dir.is_dir() and os.access(self._dir, os.W_OK)
        except ImportError:
            return False

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.flac"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
