"""
arj-comment adapter -- stores chunks in ARJ archive comment field (in-process fallback).

ARJ writing requires the arj binary. Falls back to in-process dict.
"""
from __future__ import annotations
import asyncio, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "arj-comment"


class ArjCommentAdapter(Adapter):
    """Store chunks in ARJ archive comment field (in-process + stub file)."""

    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 65_536) -> None:
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes
        self._store: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "archive-comment", "format": "arj"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            from picard.chunker import Chunk
            c = Chunk.decode(encoded_chunk)
            tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
        except Exception:
            tok = uuid.uuid4().hex
        self._store[tok] = encoded_chunk
        p = self._dir / f"{tok}.arj.txt"
        await asyncio.to_thread(p.write_text, encoded_chunk, "utf-8")
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{tok}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        tok = ref.location.removeprefix(f"{_NAME}://")
        if tok in self._store:
            return self._store[tok]
        p = self._dir / f"{tok}.arj.txt"
        return await asyncio.to_thread(p.read_text, "utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        tok = ref.location.removeprefix(f"{_NAME}://")
        self._store.pop(tok, None)
        p = self._dir / f"{tok}.arj.txt"
        try:
            p.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        results = [
            StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{tok}")
            for tok in self._store if manifest_id in tok
        ]
        for p in self._dir.glob("*.arj.txt"):
            if manifest_id in p.name:
                tok = p.name.replace(".arj.txt", "")
                loc = f"{_NAME}://{tok}"
                if not any(r.location == loc for r in results):
                    results.append(StoredChunkRef(adapter_name=_NAME, location=loc))
        return results

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
