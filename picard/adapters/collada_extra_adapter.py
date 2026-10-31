"""
collada-extra adapter -- stores chunks in COLLADA extra data elements.

No external dependencies.
"""
from __future__ import annotations
import asyncio, os, uuid, xml.etree.ElementTree as ET
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "collada-extra"


class ColladaExtraAdapter(Adapter):
    """Store chunks in COLLADA <extra> elements."""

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
            tags={"substrate": "file-extra", "format": "dae"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w() -> Path:
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            root = ET.Element("COLLADA", version="1.4.1",
                              attrib={"xmlns": "http://www.collada.org/2005/11/COLLADASchema"})
            asset = ET.SubElement(root, "asset")
            extra = ET.SubElement(asset, "extra")
            tech = ET.SubElement(extra, "technique", profile="picard")
            ET.SubElement(tech, "chunk").text = encoded_chunk
            ET.SubElement(tech, "token").text = tok
            p = self._dir / f"{tok}.dae"
            ET.ElementTree(root).write(str(p), encoding="unicode", xml_declaration=True)
            return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        text = await asyncio.to_thread(p.read_text, "utf-8")
        root = ET.fromstring(text)
        for el in root.iter():
            if el.tag.endswith("}chunk") or el.tag == "chunk":
                return el.text or ""
        raise ValueError(f"no chunk element in {p}")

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
            for f in self._dir.glob("*.dae")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
