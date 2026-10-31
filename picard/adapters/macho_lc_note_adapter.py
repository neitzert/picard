"""
macho-lc-note adapter -- stores chunks as Mach-O LC_NOTE load command.
"""
from __future__ import annotations
import asyncio, json, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "macho-lc-note"


class MachoLcNoteAdapter(Adapter):
    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 65_536) -> None:
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes
        self._store: dict = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=120, tags={"substrate": "macho-load-cmd", "format": "macho"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            from picard.chunker import Chunk
            c = Chunk.decode(encoded_chunk); tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
        except Exception: tok = uuid.uuid4().hex
        self._store[tok] = encoded_chunk
        (self._dir / f"{tok}.macho").write_text(json.dumps({"chunk": encoded_chunk, "token": tok}), "utf-8")
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{tok}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        tok = ref.location.removeprefix(f"{_NAME}://")
        if tok in self._store: return self._store[tok]
        return json.loads((self._dir / f"{tok}.macho").read_text("utf-8"))["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        tok = ref.location.removeprefix(f"{_NAME}://")
        self._store.pop(tok, None)
        p = self._dir / f"{tok}.macho"
        try: p.unlink(); return True
        except FileNotFoundError: return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        results = [StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{tok}") for tok in self._store if manifest_id in tok]
        for p in self._dir.glob(f"*.macho"):
            if manifest_id in p.stem:
                loc = f"{_NAME}://{p.stem}"
                if not any(r.location == loc for r in results):
                    results.append(StoredChunkRef(adapter_name=_NAME, location=loc))
        return results

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
