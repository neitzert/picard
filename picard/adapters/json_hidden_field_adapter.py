"""JSON hidden field adapter -- stores chunks in a rarely-inspected JSON field.

Uses a double-underscore prefixed key `__picard` in a JSON document stored as
a file. Carrier files: ~/.picard/stego/json-hidden-field/.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "json-hidden-field"
_STORE = Path.home() / ".picard" / "stego" / "json-hidden-field"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class JsonHiddenFieldAdapter(Adapter):

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=True,
            tags={"substrate": "json-hidden-double-underscore-field"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_id = uuid.uuid4().hex
        _STORE.mkdir(parents=True, exist_ok=True)
        path = _STORE / f"{manifest_id}_{chunk_id}.json"
        doc = {
            "id": chunk_id,
            "type": "document",
            "__picard": encoded_chunk,
            "__picard_manifest": manifest_id,
        }
        path.write_text(json.dumps(doc), encoding="utf-8")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path), "chunk_id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        doc = json.loads(Path(loc["path"]).read_text(encoding="utf-8"))
        return doc["__picard"]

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
        for f in _STORE.glob(f"{manifest_id}_*.json"):
            chunk_id = f.stem.split("_", 1)[-1]
            refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f), "chunk_id": chunk_id})))
        return refs

    async def health_check(self) -> bool:
        try:
            _STORE.mkdir(parents=True, exist_ok=True)
            return True
        except Exception:
            return False
