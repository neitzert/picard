"""M3U8 playlist comment adapter -- stores chunks in HLS playlist comment lines.

Each write_chunk creates an .m3u8 file with a #PICARD comment embedding
the chunk. Standard HLS parsers ignore unknown comment lines.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import os
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "m3u8-comment"


class M3u8CommentAdapter(Adapter):
    """Store chunks as comment lines in HLS .m3u8 playlist files."""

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
            tags={"substrate": "m3u8-comment", "format": "m3u8"},
        )

    def _token(self, ref: StoredChunkRef) -> str:
        return Path(ref.location.removeprefix(f"{_NAME}://")).stem

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                token = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                token = uuid.uuid4().hex
            path = self._dir / f"{token}.m3u8"
            content = f"#EXTM3U\n#PICARD:{token}:{encoded_chunk}\n#EXT-X-VERSION:3\n"
            path.write_text(content, encoding="utf-8")
            return path
        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix(f"{_NAME}://"))
        text = await asyncio.to_thread(path.read_text, "utf-8")
        for line in text.splitlines():
            if line.startswith("#PICARD:"):
                parts = line.split(":", 2)
                if len(parts) == 3:
                    return parts[2]
        raise ValueError(f"no PICARD comment in {path}")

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
            for f in self._dir.glob("*.m3u8")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
