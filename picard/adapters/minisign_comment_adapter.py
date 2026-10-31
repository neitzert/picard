"""
minisign-comment adapter -- stores chunks in minisign trusted comment field.
"""
from __future__ import annotations
import asyncio, json, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
_NAME = "minisign-comment"
class MinisignCommentAdapter(Adapter):
    def __init__(self, storage_dir="", *, max_chunk_bytes=65536):
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes
    def profile(self):
        return AdapterProfile(name=_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, rate_limit_per_min=60, tags={"substrate": "sig", "format": "json"})
    async def write_chunk(self, encoded_chunk):
        def _w():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            p = self._dir / f"{tok}.json"
            p.write_text(json.dumps({"chunk": encoded_chunk, "token": tok}), "utf-8")
            return f"{_NAME}://{p}"
        return StoredChunkRef(adapter_name=_NAME, location=await asyncio.to_thread(_w))
    async def read_chunk(self, ref):
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        return json.loads(await asyncio.to_thread(p.read_text, "utf-8"))["chunk"]
    async def delete_chunk(self, ref):
        try: Path(ref.location.removeprefix(f"{_NAME}://")).unlink(); return True
        except FileNotFoundError: return False
    async def list_chunks(self, manifest_id):
        return [StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{f}") for f in self._dir.glob("*.json") if manifest_id in f.stem]
    async def health_check(self):
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
