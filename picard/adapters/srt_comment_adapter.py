"""SRT subtitle comment adapter -- embeds chunk in SRT subtitle files.

The chunk is stored as a PICARD: comment line before the first cue entry.
Standard SRT parsers skip non-cue lines. No external dependencies.
"""

from __future__ import annotations

import asyncio
import os
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "srt-comment"


class SrtCommentAdapter(Adapter):
    """Store chunks as hidden lines in SRT subtitle files."""

    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 1_048_576) -> None:
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=120,
            tags={"substrate": "srt-comment", "format": "srt"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                token = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                token = uuid.uuid4().hex
            path = self._dir / f"{token}.srt"
            content = (
                f"PICARD:{token}:{encoded_chunk}\n\n"
                "1\n00:00:00,000 --> 00:00:01,000\n[picard]\n\n"
            )
            path.write_text(content, encoding="utf-8")
            return path
        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix(f"{_NAME}://"))
        text = await asyncio.to_thread(path.read_text, "utf-8")
        for line in text.splitlines():
            if line.startswith("PICARD:"):
                parts = line.split(":", 2)
                return parts[2]
        raise ValueError(f"no PICARD line in {path}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix(f"{_NAME}://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{f}")
            for f in self._dir.glob("*.srt")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
