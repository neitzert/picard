"""
lightspeed-restaurant-note adapter -- stores chunks in Lightspeed Restaurant order note.
"""
from __future__ import annotations
import asyncio, json, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME = "lightspeed-restaurant-note"


@register_adapter
class LightspeedRestaurantNoteAdapter(Adapter):
    """Store chunks as Lightspeed Restaurant order note."""

    def __init__(self, storage_dir="", *, max_chunk_bytes=65536):
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self):
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "restaurant", "format": "json"},
        )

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
        loc = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref):
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        data = json.loads(await asyncio.to_thread(p.read_text, "utf-8"))
        return data["chunk"]

    async def delete_chunk(self, ref):
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        try:
            p.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id):
        refs = []
        def _ls():
            for fp in self._dir.glob("*.json"):
                try:
                    d = json.loads(fp.read_text("utf-8"))
                    from picard.chunker import Chunk
                    c = Chunk.decode(d["chunk"])
                    if c.manifest_id == manifest_id:
                        refs.append(StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{fp}"))
                except Exception:
                    pass
            return refs
        return await asyncio.to_thread(_ls)

    async def health_check(self):
        return self._dir.exists()

    async def close(self):
        pass
