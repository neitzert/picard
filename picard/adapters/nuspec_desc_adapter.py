"""
nuspec-desc adapter -- stores chunks in NuGet .nuspec description field.

No external dependencies.
"""
from __future__ import annotations
import asyncio, os, uuid, xml.etree.ElementTree as ET
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "nuspec-desc"


class NuspecDescAdapter(Adapter):
    """Store chunks in NuGet .nuspec XML description field."""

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
            tags={"substrate": "package-manifest", "format": "nuspec"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w() -> Path:
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            root = ET.Element("package")
            meta = ET.SubElement(root, "metadata")
            ET.SubElement(meta, "id").text = "picard-stub"
            ET.SubElement(meta, "version").text = "0.0.1"
            ET.SubElement(meta, "description").text = encoded_chunk
            ET.SubElement(meta, "picard_token").text = tok
            p = self._dir / f"{tok}.nuspec"
            ET.ElementTree(root).write(str(p), encoding="unicode", xml_declaration=True)
            return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        text = await asyncio.to_thread(p.read_text, "utf-8")
        root = ET.fromstring(text)
        for desc in root.iter("description"):
            return desc.text or ""
        raise ValueError(f"no description in {p}")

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
            for f in self._dir.glob("*.nuspec")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
