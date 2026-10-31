"""HEIC/HEIF metadata adapter -- stores chunks in HEIF XMP metadata.

Requires pillow-heif. Falls back gracefully on ImportError.
"""
from __future__ import annotations
import asyncio, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "heic-metadata"


class HeicMetadataAdapter(Adapter):
    """Store chunks in HEIF/HEIC XMP metadata."""
    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 65536) -> None:
        if not storage_dir: storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir); self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes
    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False,
            rate_limit_per_min=60, tags={"substrate": "heic-xmp", "format": "heic"})
    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w():
            import pillow_heif
            from PIL import Image
            pillow_heif.register_heif_opener()
            try:
                from picard.chunker import Chunk; c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception: tok = uuid.uuid4().hex
            path = self._dir / f"{tok}.heic"
            img = Image.new("RGB", (1, 1), (255, 255, 255))
            xmp = f'''<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
  <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
    <rdf:Description xmlns:picard="https://picard.store/">
      <picard:chunk>{encoded_chunk}</picard:chunk>
      <picard:token>{tok}</picard:token>
    </rdf:Description>
  </rdf:RDF>
</x:xmpmeta>'''
            heif_file = pillow_heif.from_pillow(img)
            heif_file.info["xmp"] = xmp.encode("utf-8")
            heif_file.save(str(path))
            return path
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")
    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _r():
            import pillow_heif
            pillow_heif.register_heif_opener()
            p = Path(ref.location.removeprefix(f"{_NAME}://"))
            heif_file = pillow_heif.open_heif(str(p))
            xmp = heif_file.info.get("xmp", b"").decode("utf-8", errors="replace")
            start = xmp.find("<picard:chunk>") + len("<picard:chunk>")
            end = xmp.find("</picard:chunk>")
            if start < len("<picard:chunk>") or end < 0:
                raise ValueError("no picard chunk in HEIC XMP")
            return xmp[start:end]
        return await asyncio.to_thread(_r)
    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        try: p.unlink(); return True
        except FileNotFoundError: return False
    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{f}")
                for f in self._dir.glob("*.heic") if manifest_id in f.stem]
    async def health_check(self) -> bool:
        try: import pillow_heif; return self._dir.is_dir() and os.access(self._dir, os.W_OK)
        except ImportError: return False
