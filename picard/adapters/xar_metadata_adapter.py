"""
xar-metadata adapter -- stores chunks in XAR (Extensible Archive) TOC metadata.

XAR is a ZIP-like archive with an XML TOC. Pure stdlib.
"""
from __future__ import annotations
import asyncio, gzip, io, os, struct, uuid, xml.etree.ElementTree as ET
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "xar-metadata"
XAR_MAGIC = b"\x78\x61\x72\x21"


class XarMetadataAdapter(Adapter):
    """Store chunks in XAR archive TOC metadata element."""

    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 65_536) -> None:
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=120,
            tags={"substrate": "archive-metadata", "format": "xar"},
        )

    def _build_xar(self, encoded_chunk: str, tok: str) -> bytes:
        root = ET.Element("xar")
        toc = ET.SubElement(root, "toc")
        ET.SubElement(toc, "picard-chunk").text = encoded_chunk
        ET.SubElement(toc, "picard-token").text = tok
        toc_xml = ET.tostring(root, encoding="unicode", xml_declaration=False).encode("utf-8")
        toc_compressed = gzip.compress(toc_xml)
        header = struct.pack(">4sHHQQI",
            XAR_MAGIC, 28, 1,
            len(toc_compressed), len(toc_xml),
            0,
        )
        return header + toc_compressed

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w() -> Path:
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            binary = self._build_xar(encoded_chunk, tok)
            p = self._dir / f"{tok}.xar"
            p.write_bytes(binary)
            return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        data = await asyncio.to_thread(p.read_bytes)
        magic, hdr_size, ver, toc_len_compressed, toc_len_uncompressed, cksum_algo = struct.unpack(">4sHHQQI", data[:28])
        toc_compressed = data[28:28 + toc_len_compressed]
        toc_xml = gzip.decompress(toc_compressed)
        root = ET.fromstring(toc_xml)
        for el in root.iter("picard-chunk"):
            return el.text or ""
        raise ValueError(f"no picard-chunk in {p}")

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
            for f in self._dir.glob("*.xar")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
