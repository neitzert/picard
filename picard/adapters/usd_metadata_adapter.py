"""
usd-metadata adapter -- stores chunks in USD (Universal Scene Description) metadata dict.

Uses USDA ASCII format. No external dependencies.
"""
from __future__ import annotations
import asyncio, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "usd-metadata"


class UsdMetadataAdapter(Adapter):
    """Store chunks in USD file metadata dictionary."""

    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 1_048_576) -> None:
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=120,
            tags={"substrate": "file-metadata", "format": "usda"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w() -> Path:
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            content = (
                '#usda 1.0\n'
                '(\n'
                f'    customLayerData = {{\n'
                f'        string picardChunk = "{encoded_chunk}"\n'
                f'        string picardToken = "{tok}"\n'
                '    }\n'
                ')\n'
            )
            p = self._dir / f"{tok}.usda"
            p.write_text(content, "utf-8")
            return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        text = await asyncio.to_thread(p.read_text, "utf-8")
        for line in text.splitlines():
            if "picardChunk" in line and "=" in line:
                return line.split("=", 1)[1].strip().strip('"')
        raise ValueError(f"no picardChunk in {p}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        try:
            p.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{f}")
            for f in self._dir.glob("*.usda")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
