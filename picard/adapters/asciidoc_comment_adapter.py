"""asciidoc-comment adapter -- stores chunks as AsciiDoc comments in .adoc files.

stdlib. No external dependencies.
"""
from __future__ import annotations

import asyncio
import os
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "asciidoc-comment"
_EXT = "adoc"


class AsciiDocCommentAdapter(Adapter):
    """Store chunks as AsciiDoc single-line comments (// lines) in .adoc files."""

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
            tags={"substrate": "asciidoc-comment", "format": "adoc"},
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
            path = self._dir / f"{token}.adoc"
            # AsciiDoc single-line comment: "// " prefix
            comment = f"// picard:{token}:{encoded_chunk}\n"
            path.write_text(comment, encoding="utf-8")
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix(f"{_NAME}://"))
        text = await asyncio.to_thread(path.read_text, "utf-8")
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("// picard:"):
                payload = stripped[len("// picard:"):]
                colon = payload.index(":")
                return payload[colon + 1:]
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
            for f in self._dir.glob("*.adoc")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
