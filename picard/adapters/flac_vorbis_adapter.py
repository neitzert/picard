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

_NAME          = "flac-vorbis"
_TAG_KEY       = "PICARD"
_API_DOCS_URL  = "https://xiph.org/flac/format.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:7a83bcf334212f3f"
_AUTH_TYPE     = "none"

# Minimal valid FLAC file: fLaC magic + STREAMINFO block (type 0, last=1, length=34)
# STREAMINFO layout (34 bytes): min_bs(2) + max_bs(2) + min_fs(3) + max_fs(3)
#   + [SR(20b)|CH(3b)|BPS(5b)|total(36b)](8) + MD5(16)
# SR=44100, CH=1, BPS=16, total=0
_FLAC_SILENCE = bytes([
    0x66, 0x4C, 0x61, 0x43,              # fLaC
    0x80, 0x00, 0x00, 0x22,              # last=1, type=0, length=34
    0x00, 0x12,                          # min blocksize = 18
    0x00, 0x12,                          # max blocksize = 18
    0x00, 0x00, 0x00,                    # min framesize = 0
    0x00, 0x00, 0x00,                    # max framesize = 0
    0x0A, 0xC4, 0x40, 0xF0, 0x00, 0x00, 0x00, 0x00,  # SR=44100,CH=1,BPS=16,total=0
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,  # MD5
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,  # MD5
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
