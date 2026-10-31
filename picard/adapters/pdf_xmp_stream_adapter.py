"""PDF XMP metadata stream adapter -- stores chunks in PDF XMP metadata streams.

Creates a minimal PDF with chunk data embedded in the document-level
XMP metadata stream (the /Metadata object).  PDF viewers ignore or
display XMP metadata but do not alter it.

No external dependencies (stdlib).
"""

from __future__ import annotations

import asyncio
import json
import re
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "pdf-xmp-stream"

_XMP_TMPL = (
    '<?xpacket begin="\xef\xbb\xbf" id="W5M0MpCehiHzreSzNTczkc9d"?>'
    '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
    '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
    '<rdf:Description xmlns:picard="https://picard.dev/xmp/">'
    "<picard:chunk>{payload}</picard:chunk>"
    "</rdf:Description>"
    "</rdf:RDF>"
    "</x:xmpmeta>"
    '<?xpacket end="w"?>'
)

_EXTRACT_RE = re.compile(rb"<picard:chunk>(.*?)</picard:chunk>", re.DOTALL)


def _build_pdf(xmp_bytes: bytes) -> bytes:
    xmp_len = len(xmp_bytes)
    xmp_obj = (
        b"1 0 obj\n"
        b"<< /Type /Metadata /Subtype /XML /Length " + str(xmp_len).encode() + b" >>\n"
        b"stream\n" + xmp_bytes + b"\nendstream\nendobj\n"
    )
    catalog_obj = b"2 0 obj\n<< /Type /Catalog /Metadata 1 0 R >>\nendobj\n"
    header = b"%PDF-1.4\n"
    obj1_offset = len(header)
    obj2_offset = obj1_offset + len(xmp_obj)
    xref_pos = obj2_offset + len(catalog_obj)
    xref = (
        b"xref\n0 3\n"
        b"0000000000 65535 f \n"
        + f"{obj1_offset:010d} 00000 n \n".encode()
        + f"{obj2_offset:010d} 00000 n \n".encode()
    )
    trailer = (
        b"trailer\n<< /Size 3 /Root 2 0 R >>\nstartxref\n"
        + str(xref_pos).encode()
        + b"\n%%EOF\n"
    )
    return header + xmp_obj + catalog_obj + xref + trailer


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


class PdfXmpStreamAdapter(Adapter):
    """Store chunks in PDF XMP metadata streams."""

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
            rate_limit_per_min=60,
            tags={"substrate": "pdf-xmp-stream", "format": "pdf"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            fid = _chunk_fid(encoded_chunk)
            path = self._dir / f"{fid}.pdf"
            xmp = _XMP_TMPL.format(payload=encoded_chunk).encode("utf-8")
            path.write_bytes(_build_pdf(xmp))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            loc = json.loads(ref.location)
            path = Path(loc["path"])
            data = path.read_bytes()
            m = _EXTRACT_RE.search(data)
            if not m:
                raise ValueError("picard:chunk element not found in PDF XMP")
            return m.group(1).decode("utf-8")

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
        return [
            StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)}))
            for f in self._dir.glob("*.pdf")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir()

    async def capacity(self) -> dict:
        files = list(self._dir.glob("*.pdf"))
        return {"chunk_count": len(files), "used_bytes": sum(f.stat().st_size for f in files)}
