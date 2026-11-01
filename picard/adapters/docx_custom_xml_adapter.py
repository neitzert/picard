"""DOCX custom XML adapter -- stores chunks in DOCX customXml parts.

Each write_chunk creates a minimal valid DOCX file (empty document)
with chunk data embedded in a custom XML part at customXml/item1.xml.
DOCX is a ZIP archive; Word and LibreOffice ignore unknown customXml parts.

No external dependencies (uses stdlib zipfile and xml).
"""

from __future__ import annotations

import asyncio
import io
import uuid
import zipfile
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "docx-custom-xml"
_API_DOCS_URL  = "https://learn.microsoft.com/en-us/office/open-xml/open-xml-sdk"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:f7bf105b8e0a61c4"
_AUTH_TYPE     = "none"

_CONTENT_TYPES = """\
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/customXml/item1.xml" ContentType="application/vnd.openxmlformats-officedocument.customXmlProperties+xml"/>
</Types>"""

_RELS = """\
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

_DOCUMENT = """\
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:wpc="http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas"
  xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body><w:p/></w:body>
</w:document>"""

_WORD_RELS = """\
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
</Relationships>"""


def _build_docx(payload: str) -> bytes:
    escaped = payload.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    custom_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<picard:store xmlns:picard="http://picard.store/ns/">'
        f'<picard:chunk>{escaped}</picard:chunk>'
        "</picard:store>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", _CONTENT_TYPES)
        zf.writestr("_rels/.rels", _RELS)
        zf.writestr("word/document.xml", _DOCUMENT)
        zf.writestr("word/_rels/document.xml.rels", _WORD_RELS)
        zf.writestr("customXml/item1.xml", custom_xml)
    return buf.getvalue()


def _extract_payload(docx_bytes: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        xml = zf.read("customXml/item1.xml").decode("utf-8")
    start = xml.find("<picard:chunk>")
    end = xml.find("</picard:chunk>")
    if start < 0 or end < 0:
        raise ValueError("no picard:chunk element in customXml/item1.xml")
    raw = xml[start + 14 : end]
    return raw.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


class DocxCustomXmlAdapter(Adapter):
    """Store chunks in DOCX customXml parts."""

    def __init__(
        self,
        output_dir: str | Path,
        *,
        max_chunk_bytes: int = 1_048_576,
    ) -> None:
        self._dir = Path(output_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=True,
            rate_limit_per_min=60,
            tags={"substrate": "docx-custom-xml", "format": "docx"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.docx"
            path.write_bytes(_build_docx(encoded_chunk))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"docxxml://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("docxxml://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_payload(data)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("docxxml://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"docxxml://{f}")
            for f in self._dir.glob("*.docx")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.docx"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
