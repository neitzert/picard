"""
bson-comment-note adapter -- stores chunks as BSON documents in a configurable directory.
"""
from __future__ import annotations
import asyncio, json, os, uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "bson-comment-note"
_DIR_ENV = "BSON_COMMENT_NOTE_DIR"
_API_DOCS_URL  = "https://bsonspec.org/spec.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:5555ba66bb07f8ec"
_AUTH_TYPE     = "none"


class BsonCommentNoteAdapter(Adapter):
    """Store chunks as BSON documents."""

    def __init__(self, storage_dir: str = "", *, max_chunk_bytes: int = 65_536) -> None:
        self._dir = Path(storage_dir or os.environ.get(_DIR_ENV, ""))
        if not str(self._dir):
            raise RuntimeError(_DIR_ENV + " not set -- set it to a writable directory path")
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=1000,
            tags={'substrate': 'docs', 'format': 'json'},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import bson
        doc = {"_id": uuid.uuid4().hex, "chunk": encoded_chunk}
        raw = bson.encode(doc)
        p = self._dir / f"{doc['_id']}.bson"
        await asyncio.to_thread(p.write_bytes, raw)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": doc["_id"]}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import bson
        loc = json.loads(ref.location)
        p = self._dir / f"{loc['id']}.bson"
        doc = bson.decode(await asyncio.to_thread(p.read_bytes))
        return doc["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        p = self._dir / f"{loc['id']}.bson"
        try:
            await asyncio.to_thread(p.unlink); return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import bson
        refs = []
        for p in self._dir.glob("*.bson"):
            try:
                doc = bson.decode(await asyncio.to_thread(p.read_bytes))
                if manifest_id in doc.get("chunk", ""):
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": doc["_id"]})))
            except Exception:
                pass
        return refs

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def close(self) -> None:
        pass
