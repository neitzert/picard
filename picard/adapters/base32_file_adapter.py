"""Base32 file adapter -- stores chunks as Base32-encoded data files.

Useful where Base64 is blocked (case-insensitive environments).
Carrier files: ~/.picard/stego/base32-file/.
"""
from __future__ import annotations

import base64
import json
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "base32-file"
_STORE = Path.home() / ".picard" / "stego" / "base32-file"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class Base32FileAdapter(Adapter):

    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 65536) -> None:
        if not storage_dir:
            self._store = _STORE
        else:
            self._store = Path(storage_dir)
        self._store.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=True,
            tags={"substrate": "base32-encoded-file"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_id = uuid.uuid4().hex
        self._store.mkdir(parents=True, exist_ok=True)
        path = self._store / f"{manifest_id}_{chunk_id}.b32"
        b32 = base64.b32encode(encoded_chunk.encode("utf-8")).decode("ascii")
        path.write_text(b32, encoding="ascii")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path), "chunk_id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        b32 = Path(loc["path"]).read_text(encoding="ascii").strip()
        return base64.b32decode(b32.encode("ascii")).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            p = Path(loc["path"])
        except (KeyError, TypeError):
            return False
        if p.exists():
            p.unlink()
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not self._store.exists():
            return []
        refs = []
        for f in self._store.glob(f"{manifest_id}_*.b32"):
            chunk_id = f.stem.split("_", 1)[-1]
            refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f), "chunk_id": chunk_id})))
        return refs

    async def health_check(self) -> bool:
        try:
            self._store.mkdir(parents=True, exist_ok=True)
            return True
        except Exception:
            return False
