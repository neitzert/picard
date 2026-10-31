"""CSS custom property adapter -- stores chunks in CSS custom property declarations.

Writes a CSS file with chunk data stored in a --picard-chunk custom property
on the :root selector.  CSS custom properties are preserved verbatim by any
CSS parser but have no visual effect unless explicitly referenced.

No external dependencies (stdlib).
"""

from __future__ import annotations

import asyncio
import json
import re
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "css-custom-property"

_CSS_TMPL = """:root {{
  --picard-chunk: {payload};
}}
"""

_PROP_RE = re.compile(r"--picard-chunk:\s*(.*?);", re.DOTALL)


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


class CssCustomPropertyAdapter(Adapter):
    """Store chunks in CSS --picard-chunk custom property declarations."""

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
            tags={"substrate": "css-custom-property", "format": "css"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            fid = _chunk_fid(encoded_chunk)
            path = self._dir / f"{fid}.css"
            path.write_text(_CSS_TMPL.format(payload=encoded_chunk), encoding="utf-8")
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            loc = json.loads(ref.location)
            path = Path(loc["path"])
            text = path.read_text(encoding="utf-8")
            m = _PROP_RE.search(text)
            if not m:
                raise ValueError("--picard-chunk property not found in CSS file")
            return m.group(1).strip()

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
            for f in self._dir.glob("*.css")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir()

    async def capacity(self) -> dict:
        files = list(self._dir.glob("*.css"))
        return {"chunk_count": len(files), "used_bytes": sum(f.stat().st_size for f in files)}
