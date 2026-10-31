"""
threemf-metadata adapter -- stores chunks in 3MF extension metadata.

3MF is a ZIP-based XML format. Pure stdlib.
"""
from __future__ import annotations
import asyncio, io, os, uuid, xml.etree.ElementTree as ET, zipfile
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "threemf-metadata"
_NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
_NS_PICARD = "http://picard.dev/3mf/2024"


class ThreemfMetadataAdapter(Adapter):
    """Store chunks in 3MF archive metadata."""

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
            tags={"substrate": "file-metadata", "format": "3mf"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w() -> Path:
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            ET.register_namespace("", _NS)
            ET.register_namespace("p", _NS_PICARD)
            root = ET.Element(f"{{{_NS}}}model", unit="millimeter")
            meta_chunk = ET.SubElement(root, f"{{{_NS_PICARD}}}chunk")
            meta_chunk.text = encoded_chunk
            meta_tok = ET.SubElement(root, f"{{{_NS_PICARD}}}token")
            meta_tok.text = tok
            buf = io.StringIO()
            ET.ElementTree(root).write(buf, encoding="unicode", xml_declaration=True)
            model_xml = buf.getvalue()
            p = self._dir / f"{tok}.3mf"
            with zipfile.ZipFile(str(p), "w") as zf:
                zf.writestr("3D/3dmodel.model", model_xml)
            return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        with zipfile.ZipFile(str(p), "r") as zf:
            model_xml = zf.read("3D/3dmodel.model").decode("utf-8")
        root = ET.fromstring(model_xml)
        for el in root:
            if "chunk" in el.tag:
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
            for f in self._dir.glob("*.3mf")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
