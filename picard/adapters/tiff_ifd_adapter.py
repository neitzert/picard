"""TIFF IFD adapter -- stores chunks in TIFF custom IFD tag entries.

Writes a minimal valid TIFF with chunk data in tag 50000 (unregistered
private-use range).  Readable by any TIFF-aware tool; ignored by most.

Requires: Pillow
"""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "tiff-ifd"
_TAG_ID = 50000


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


class TiffIfdAdapter(Adapter):
    """Store chunks in TIFF private IFD tag 50000."""

    def __init__(self, output_dir: str | Path, *, max_chunk_bytes: int = 65_536) -> None:
        self._dir = Path(output_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=120,
            tags={"substrate": "tiff-ifd-tag", "format": "tiff"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            from PIL import Image
            fid = _chunk_fid(encoded_chunk)
            path = self._dir / f"{fid}.tiff"
            img = Image.new("RGB", (1, 1), (255, 255, 255))
            tag_data = {_TAG_ID: encoded_chunk}
            img.save(str(path), format="TIFF", tiffinfo=tag_data)
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            from PIL import Image
            loc = json.loads(ref.location)
            path = Path(loc["path"])
            with Image.open(str(path)) as img:
                tag_data = img.tag_v2 if hasattr(img, "tag_v2") else img.tag
                if _TAG_ID not in tag_data:
                    raise KeyError(f"tag {_TAG_ID} not found in TIFF")
                val = tag_data[_TAG_ID]
                if isinstance(val, (list, tuple)):
                    val = val[0]
                return str(val)

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        path = Path(loc["path"])
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for f in self._dir.glob("*.tiff"):
            if manifest_id in f.stem:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
        return refs

    async def health_check(self) -> bool:
        try:
            from PIL import Image
            return self._dir.is_dir()
        except ImportError:
            return False

    async def capacity(self) -> dict:
        files = list(self._dir.glob("*.tiff"))
        return {"chunk_count": len(files), "used_bytes": sum(f.stat().st_size for f in files)}
