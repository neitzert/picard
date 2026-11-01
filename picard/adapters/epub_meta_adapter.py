"""EPUB metadata adapter -- stores chunks in EPUB OPF dc:description field.

Each write_chunk creates a minimal valid EPUB 2.0 file with chunk data
embedded in the OPF package's <dc:description> element.  EPUB is a
ZIP archive; any EPUB reader loads the book and ignores the description.

No external dependencies (uses stdlib zipfile).
"""

from __future__ import annotations

import asyncio
import io
import uuid
import zipfile
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "epub-meta"
_API_DOCS_URL  = "https://idpf.org/epub/201"
_API_VERSION   = "EPUB-2.0"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:ea4a665dfc21bb6c"
_AUTH_TYPE     = "none"

_CONTAINER = """\
<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>"""

_CONTENT_HTML = """\
<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN" "http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">
<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Empty</title></head>
<body><p/></body></html>"""


def _build_epub(payload: str) -> bytes:
    escaped = payload.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    opf = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="2.0" unique-identifier="BookId">\n'
        '  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:opf="http://www.idpf.org/2007/opf">\n'
        '    <dc:title>Empty</dc:title>\n'
        '    <dc:language>en</dc:language>\n'
        '    <dc:identifier id="BookId">urn:uuid:00000000-0000-0000-0000-000000000000</dc:identifier>\n'
        f'    <dc:description>{escaped}</dc:description>\n'
        '  </metadata>\n'
        '  <manifest>\n'
        '    <item id="c1" href="content.html" media-type="application/xhtml+xml"/>\n'
        '    <item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>\n'
        '  </manifest>\n'
        '  <spine toc="ncx"><itemref idref="c1"/></spine>\n'
        '</package>'
    )
    ncx = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">\n'
        '  <head><meta name="dtb:uid" content="urn:uuid:00000000-0000-0000-0000-000000000000"/></head>\n'
        '  <docTitle><text>Empty</text></docTitle>\n'
        '  <navMap><navPoint id="n1" playOrder="1"><navLabel><text>Start</text></navLabel>'
        '<content src="content.html"/></navPoint></navMap>\n'
        '</ncx>'
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("mimetype", "application/epub+zip")
        zf.writestr("META-INF/container.xml", _CONTAINER)
        zf.writestr("OEBPS/content.opf", opf)
        zf.writestr("OEBPS/toc.ncx", ncx)
        zf.writestr("OEBPS/content.html", _CONTENT_HTML)
    return buf.getvalue()


def _extract_payload(epub_bytes: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(epub_bytes)) as zf:
        xml = zf.read("OEBPS/content.opf").decode("utf-8")
    start = xml.find("<dc:description>")
    end = xml.find("</dc:description>")
    if start < 0 or end < 0:
        raise ValueError("no dc:description in OPF")
    raw = xml[start + 16 : end]
    return raw.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


class EpubMetaAdapter(Adapter):
    """Store chunks in EPUB OPF dc:description fields."""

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
            tags={"substrate": "epub-opf-metadata", "format": "epub"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.epub"
            path.write_bytes(_build_epub(encoded_chunk))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"epubmeta://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("epubmeta://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_payload(data)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("epubmeta://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"epubmeta://{f}")
            for f in self._dir.glob("*.epub")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.epub"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
