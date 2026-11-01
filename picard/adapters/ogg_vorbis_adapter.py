"""OGG Vorbis comment adapter -- stores chunks in OGG Vorbis user comments.

Each write_chunk creates a minimal OGG Vorbis file with chunk data
embedded as a PICARD=<encoded_chunk> user comment field.

Requires: mutagen
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "ogg-vorbis"
_TAG_KEY       = "PICARD"
_API_DOCS_URL  = "https://www.xiph.org/vorbis/doc/v-comment.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:7c18b0478cecab04"
_AUTH_TYPE     = "none"


class OggVorbisAdapter(Adapter):
    """Store chunks in OGG Vorbis user comment fields."""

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
            tags={"requires": "mutagen", "substrate": "ogg-vorbis-comment", "format": "ogg"},
        )

    @staticmethod
    def _write_minimal_ogg(path: Path) -> None:
        import numpy as np
        import soundfile as sf
        sf.write(str(path), np.zeros((100,), dtype=np.float32), 44100, format="OGG", subtype="VORBIS")

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from mutagen.oggvorbis import OggVorbis
            except ImportError as e:
                raise ImportError("mutagen required: pip install mutagen") from e
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.ogg"
            OggVorbisAdapter._write_minimal_ogg(path)
            audio = OggVorbis(str(path))
            audio[_TAG_KEY] = [encoded_chunk]
            audio.save()
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"oggvbis://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            from mutagen.oggvorbis import OggVorbis
            path = Path(ref.location.removeprefix("oggvbis://"))
            audio = OggVorbis(str(path))
            values = audio.get(_TAG_KEY)
            if not values:
                raise KeyError(f"no {_TAG_KEY} tag in {path}")
            return values[0]

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("oggvbis://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"oggvbis://{f}")
            for f in self._dir.glob("*.ogg")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        try:
            import mutagen.oggvorbis  # noqa: F401
            import os
            return self._dir.is_dir() and os.access(self._dir, os.W_OK)
        except ImportError:
            return False

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.ogg"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
