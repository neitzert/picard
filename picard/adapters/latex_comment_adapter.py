"""
latex-comment adapter -- stores chunks as comment lines in .tex files.

stdlib.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import os
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "latex-comment"
_EXT = "tex"
_COMMENT_START = '% picard:'
_COMMENT_END = ''


class LatexCommentAdapter(Adapter):
    """Store chunks as comment lines in .tex files."""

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
            tags={"substrate": "latex-comment", "format": "tex"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                token = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                parts = encoded_chunk.split(":")
                mid = parts[2] if len(parts) >= 3 and parts[0] == "PCHK" else ""
                token = f"{mid}_{uuid.uuid4().hex}" if mid else uuid.uuid4().hex
            path = self._dir / f"{token}.tex"
            comment = _COMMENT_START + token + ":" + encoded_chunk + _COMMENT_END
            path.write_text(comment + "\n", encoding="utf-8")
            return path
        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix(f"{_NAME}://"))
        text = await asyncio.to_thread(path.read_text, "utf-8")
        for line in text.splitlines():
            if _COMMENT_START not in line:
                continue
            after = line[line.index(_COMMENT_START) + len(_COMMENT_START):]
            if _COMMENT_END.strip() and _COMMENT_END.strip() in after:
                after = after[:after.rfind(_COMMENT_END.strip())]
            after = after.strip()
            if ":" in after:
                colon = after.index(":")
                return after[colon + 1:]
        raise ValueError(f"no picard comment in {path}")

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
            for f in self._dir.glob(f"*.tex")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
