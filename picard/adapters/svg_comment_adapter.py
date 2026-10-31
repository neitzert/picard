"""SVG XML comment adapter -- stores chunks as XML comments in SVG files.

Carrier files live in ~/.picard/stego/svg-comment/.
"""
from __future__ import annotations

import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "svg-comment"
_DEFAULT_STORE = Path.home() / ".picard" / "stego" / "svg-comment"
_SVG_TEMPLATE = '<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg"><!-- PICARD:{chunk} --></svg>\n'


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class SvgCommentAdapter(Adapter):

    def __init__(self, output_dir: "str | Path | None" = None) -> None:
        self._store = Path(output_dir) if output_dir is not None else _DEFAULT_STORE

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=True,
            tags={"substrate": "svg-xml-comment"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_id = uuid.uuid4().hex
        self._store.mkdir(parents=True, exist_ok=True)
        path = self._store / f"{manifest_id}_{chunk_id}.svg"
        path.write_text(_SVG_TEMPLATE.format(chunk=encoded_chunk), encoding="utf-8")
        return StoredChunkRef(adapter_name=_NAME, location=f"svgcmt://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("svgcmt://"))
        content = path.read_text(encoding="utf-8")
        prefix = "<!-- PICARD:"
        start = content.index(prefix) + len(prefix)
        end = content.index(" -->", start)
        return content[start:end]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        p = Path(ref.location.removeprefix("svgcmt://"))
        try:
            p.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not self._store.exists():
            return []
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"svgcmt://{f}")
            for f in self._store.glob(f"{manifest_id}_*.svg")
        ]

    async def health_check(self) -> bool:
        try:
            self._store.mkdir(parents=True, exist_ok=True)
            return True
        except Exception:
            return False
