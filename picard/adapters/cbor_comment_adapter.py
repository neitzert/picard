"""
cbor-comment adapter -- stores chunks as CBOR-encoded files in a configurable directory.
"""
from __future__ import annotations
import asyncio, json, os, uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "cbor-comment"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc8949"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"
_DIR_ENV = "CBOR_COMMENT_DIR"


class CborCommentAdapter(Adapter):
    """Store chunks as CBOR-encoded files."""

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
            tags={'substrate': 'serialization', 'category': 'cbor'},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import cbor2
        doc_id = uuid.uuid4().hex
        raw = cbor2.dumps({"id": doc_id, "chunk": encoded_chunk})
        p = self._dir / f"{doc_id}.cbor"
        await asyncio.to_thread(p.write_bytes, raw)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": doc_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import cbor2
        loc = json.loads(ref.location)
        p = self._dir / f"{loc['id']}.cbor"
        doc = cbor2.loads(await asyncio.to_thread(p.read_bytes))
        return doc["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        p = self._dir / f"{loc['id']}.cbor"
        try:
            await asyncio.to_thread(p.unlink); return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import cbor2
        refs = []
        for p in self._dir.glob("*.cbor"):
            try:
                doc = cbor2.loads(await asyncio.to_thread(p.read_bytes))
                if manifest_id in doc.get("chunk", ""):
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": doc["id"]})))
            except Exception:
                pass
        return refs

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def close(self) -> None:
        pass
