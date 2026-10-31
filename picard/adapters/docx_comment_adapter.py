"""DOCX comment adapter -- stores chunks in Word document revision comments.

Each chunk becomes a comment annotation in a .docx file.  Comments are
stored in word/comments.xml inside the OOXML ZIP archive.

Requires: python-docx
"""

from __future__ import annotations

import asyncio
import io
import json
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "docx-comment"


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


_COMMENTS_XML_TMPL = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:comments xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    '<w:comment w:id="1" w:author="picard" w:date="2024-01-01T00:00:00Z" w:initials="P">'
    '<w:p><w:r><w:t xml:space="preserve">{payload}</w:t></w:r></w:p>'
    '</w:comment>'
    '</w:comments>'
)


class DocxCommentAdapter(Adapter):
    """Store chunks as comments inside DOCX files."""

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
            tags={"substrate": "docx-comment", "format": "docx"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            from docx import Document
            fid = _chunk_fid(encoded_chunk)
            path = self._dir / f"{fid}.docx"
            doc = Document()
            doc.add_paragraph(".")
            doc.save(str(path))
            comments_xml = _COMMENTS_XML_TMPL.format(payload=encoded_chunk).encode("utf-8")
            with zipfile.ZipFile(str(path), "r") as zin:
                contents = {n: zin.read(n) for n in zin.namelist()}
            contents["word/comments.xml"] = comments_xml
            ct = contents.get("[Content_Types].xml", b"").decode("utf-8")
            if "comments" not in ct:
                ct = ct.replace(
                    "</Types>",
                    '<Override PartName="/word/comments.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"/></Types>',
                )
                contents["[Content_Types].xml"] = ct.encode("utf-8")
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zout:
                for n, data in contents.items():
                    zout.writestr(n, data)
            path.write_bytes(buf.getvalue())
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            loc = json.loads(ref.location)
            path = Path(loc["path"])
            with zipfile.ZipFile(str(path), "r") as z:
                if "word/comments.xml" not in z.namelist():
                    raise KeyError("no comments.xml in docx")
                xml_data = z.read("word/comments.xml")
            root = ET.fromstring(xml_data)
            for t_elem in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"):
                if t_elem.text:
                    return t_elem.text
            raise KeyError("no text found in docx comments")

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
            for f in self._dir.glob("*.docx")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        try:
            from docx import Document
            return self._dir.is_dir()
        except ImportError:
            return False

    async def capacity(self) -> dict:
        files = list(self._dir.glob("*.docx"))
        return {"chunk_count": len(files), "used_bytes": sum(f.stat().st_size for f in files)}
