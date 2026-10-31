"""SVG comment adapter -- stores chunks in SVG XML comment nodes.

Each write_chunk creates a minimal SVG file with chunk data inside an
XML comment.  The SVG is structurally valid and renders as a 1x1 white
rectangle.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "svg-comment"
_MARKER = "PICARD:"


def _build_svg(payload: str) -> str:
    escaped = payload.replace("--", "‒‒")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<!-- {_MARKER}{escaped} -->\n'
        '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1">'
        '<rect width="1" height="1" fill="white"/>'
        "</svg>\n"
    )


def _extract_comment(svg_text: str) -> str:
    start_tag = f"<!-- {_MARKER}"
    end_tag = " -->"
    start = svg_text.find(start_tag)
    if start < 0:
        raise ValueError("PICARD comment not found in SVG")
    start += len(start_tag)
    end = svg_text.find(end_tag, start)
    if end < 0:
        raise ValueError("malformed PICARD comment in SVG")
    raw = svg_text[start:end]
    return raw.replace("‒‒", "--")


class SvgCommentAdapter(Adapter):
    """Store chunks in SVG XML comment nodes."""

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
            rate_limit_per_min=120,
            tags={"substrate": "svg-xml-comment", "format": "svg"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.svg"
            path.write_text(_build_svg(encoded_chunk), encoding="utf-8")
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"svgcmt://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("svgcmt://"))
        text = await asyncio.to_thread(path.read_text, "utf-8")
        return _extract_comment(text)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("svgcmt://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"svgcmt://{f}")
            for f in self._dir.glob("*.svg")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.svg"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
