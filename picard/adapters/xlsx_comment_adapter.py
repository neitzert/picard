"""XLSX comment adapter -- stores chunks in Excel cell comments (notes).

Each chunk becomes a comment on cell A1 in a minimal spreadsheet.
Comments are stored in xl/comments1.xml inside the OOXML ZIP.

Requires: openpyxl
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

_NAME = "xlsx-comment"


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


_COMMENTS_XML_TMPL = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<comments xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
    "<authors><author>picard</author></authors>"
    "<commentList>"
    '<comment ref="A1" authorId="0">'
    "<text><r><t xml:space=\"preserve\">{payload}</t></r></text>"
    "</comment>"
    "</commentList>"
    "</comments>"
)

_VML_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<xml xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office"'
    ' xmlns:x="urn:schemas-microsoft-com:office:excel">'
    '<v:shape id="_x0000_s1025" type="#_x0000_t202"'
    ' style="position:absolute;margin-left:59.25pt;margin-top:1.5pt;width:108pt;height:59.25pt;z-index:1;visibility:hidden"'
    ' fillcolor="#ffffe1" o:insetmode="auto">'
    "<v:fill color2=\"#ffffe1\"/>"
    "<v:shadow on=\"t\" color=\"black\" obscured=\"t\"/>"
    "<v:path o:connecttype=\"none\"/>"
    "<v:textbox style=\"mso-direction-alt:auto\"><div style=\"text-align:left\"/></v:textbox>"
    "<x:ClientData ObjectType=\"Note\">"
    "<x:MoveWithCells/><x:SizeWithCells/>"
    "<x:Row>0</x:Row><x:Column>0</x:Column>"
    "</x:ClientData>"
    "</v:shape>"
    "</xml>"
)


class XlsxCommentAdapter(Adapter):
    """Store chunks in Excel cell comment notes."""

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
            tags={"substrate": "xlsx-cell-comment", "format": "xlsx"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            from openpyxl import Workbook
            fid = _chunk_fid(encoded_chunk)
            path = self._dir / f"{fid}.xlsx"
            wb = Workbook()
            ws = wb.active
            ws["A1"] = "."
            buf = io.BytesIO()
            wb.save(buf)
            buf.seek(0)
            with zipfile.ZipFile(buf, "r") as zin:
                contents = {n: zin.read(n) for n in zin.namelist()}
            contents["xl/comments1.xml"] = _COMMENTS_XML_TMPL.format(payload=encoded_chunk).encode("utf-8")
            contents["xl/drawings/vmlDrawing1.vml"] = _VML_XML.encode("utf-8")
            ct = contents.get("[Content_Types].xml", b"").decode("utf-8")
            if "comments1" not in ct:
                ct = ct.replace(
                    "</Types>",
                    '<Override PartName="/xl/comments1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.comments+xml"/></Types>',
                )
                contents["[Content_Types].xml"] = ct.encode("utf-8")
            rels_key = "xl/worksheets/_rels/sheet1.xml.rels"
            existing_rels = contents.get(
                rels_key,
                b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"></Relationships>',
            ).decode("utf-8")
            if "comments1" not in existing_rels:
                existing_rels = existing_rels.replace(
                    "</Relationships>",
                    '<Relationship Id="rId99" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments" Target="../comments1.xml"/></Relationships>',
                )
                contents[rels_key] = existing_rels.encode("utf-8")
            out_buf = io.BytesIO()
            with zipfile.ZipFile(out_buf, "w", zipfile.ZIP_DEFLATED) as zout:
                for n, data in contents.items():
                    zout.writestr(n, data)
            path.write_bytes(out_buf.getvalue())
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            loc = json.loads(ref.location)
            path = Path(loc["path"])
            with zipfile.ZipFile(str(path), "r") as z:
                if "xl/comments1.xml" not in z.namelist():
                    raise KeyError("no comments1.xml in xlsx")
                xml_data = z.read("xl/comments1.xml")
            root = ET.fromstring(xml_data)
            for t_elem in root.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"):
                if t_elem.text:
                    return t_elem.text
            raise KeyError("no text in xlsx comments")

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
            for f in self._dir.glob("*.xlsx")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        try:
            from openpyxl import Workbook
            return self._dir.is_dir()
        except ImportError:
            return False

    async def capacity(self) -> dict:
        files = list(self._dir.glob("*.xlsx"))
        return {"chunk_count": len(files), "used_bytes": sum(f.stat().st_size for f in files)}
