"""
base58-comment adapter -- stores chunks as JSON files in a configurable directory.

Directory path configured via BASE58_COMMENT_DIR (must be set explicitly -- no default).
"""
from __future__ import annotations
import asyncio, json, os, uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "base58-comment"
_DIR_ENV       = "BASE58_COMMENT_DIR"
_API_DOCS_URL  = "https://en.bitcoin.it/wiki/Base58Check_encoding"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class Base58CommentAdapter(Adapter):
    """Store chunks in files at a configurable directory path."""

    def __init__(self, storage_dir: str = "", *, max_chunk_bytes: int = 65_536) -> None:
        self._dir = Path(storage_dir or os.environ.get(_DIR_ENV, ""))
        if not str(self._dir):
            raise RuntimeError(_DIR_ENV + " not set -- set it to a writable directory path")
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=1000,
            tags={'substrate': 'encoding', 'format': 'json'},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk_id = uuid.uuid4().hex
        p = self._dir / f"{chunk_id}.json"
        await asyncio.to_thread(p.write_text, json.dumps({"id": chunk_id, "chunk": encoded_chunk}), "utf-8")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        p = self._dir / f"{loc['id']}.json"
        data = json.loads(await asyncio.to_thread(p.read_text, "utf-8"))
        return data["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        p = self._dir / f"{loc['id']}.json"
        try:
            await asyncio.to_thread(p.unlink)
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for p in self._dir.glob("*.json"):
            try:
                data = json.loads(await asyncio.to_thread(p.read_text, "utf-8"))
                if manifest_id in data.get("chunk", ""):
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": data["id"]})))
            except Exception:
                pass
        return refs

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def close(self) -> None:
        pass
