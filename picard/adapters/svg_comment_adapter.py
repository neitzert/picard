"""SVG XML comment adapter -- stores chunks as XML comments in SVG files.

Carrier files live in ~/.picard/stego/svg-comment/.
"""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "svg-comment"
_STORE = Path.home() / ".picard" / "stego" / "svg-comment"
_SVG_TEMPLATE = '<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg"><!-- {chunk} --></svg>\n'


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class SvgCommentAdapter(Adapter):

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
        _STORE.mkdir(parents=True, exist_ok=True)
        path = _STORE / f"{manifest_id}_{chunk_id}.svg"
        path.write_text(_SVG_TEMPLATE.format(chunk=encoded_chunk), encoding="utf-8")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path), "chunk_id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        content = Path(loc["path"]).read_text(encoding="utf-8")
        start = content.index("<!-- ") + 5
        end = content.index(" -->")
        return content[start:end]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        p = Path(loc["path"])
        if p.exists():
            p.unlink()
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not _STORE.exists():
            return []
        refs = []
        for f in _STORE.glob(f"{manifest_id}_*.svg"):
            chunk_id = f.stem.split("_", 1)[-1]
            refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f), "chunk_id": chunk_id})))
        return refs

    async def health_check(self) -> bool:
        try:
            _STORE.mkdir(parents=True, exist_ok=True)
            return True
        except Exception:
            return False
