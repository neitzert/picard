"""ODT meta.xml adapter -- stores chunks in OpenDocument meta.xml user-defined fields.

Each write_chunk creates a minimal ODT (OpenDocument Text) file with
chunk data embedded as a <meta:user-defined> field in meta.xml.
LibreOffice and any other ODT reader ignores unknown user-defined fields.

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

_NAME = "odt-meta"
_API_DOCS_URL  = "https://docs.oasis-open.org/office/OpenDocument/v1.3/os/"
_API_VERSION   = "1.3"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"

_MANIFEST = """\
<?xml version="1.0" encoding="UTF-8"?>
<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">
  <manifest:file-entry manifest:full-path="/" manifest:version="1.2" manifest:media-type="application/vnd.oasis.opendocument.text"/>
  <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>
  <manifest:file-entry manifest:full-path="meta.xml" manifest:media-type="text/xml"/>
</manifest:manifest>"""

_CONTENT = """\
<?xml version="1.0" encoding="UTF-8"?>
<office:document-content
  xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
  xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
  office:version="1.2">
  <office:body><office:text><text:p/></office:text></office:body>
</office:document-content>"""


def _build_odt(payload: str) -> bytes:
    escaped = payload.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    meta = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<office:document-meta\n'
        '  xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"\n'
        '  xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0"\n'
        '  office:version="1.2">\n'
        '  <office:meta>\n'
        f'    <meta:user-defined meta:name="PICARD">{escaped}</meta:user-defined>\n'
        '  </office:meta>\n'
        '</office:document-meta>'
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("mimetype", "application/vnd.oasis.opendocument.text")
        zf.writestr("META-INF/manifest.xml", _MANIFEST)
        zf.writestr("content.xml", _CONTENT)
        zf.writestr("meta.xml", meta)
    return buf.getvalue()


def _extract_payload(odt_bytes: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(odt_bytes)) as zf:
        xml = zf.read("meta.xml").decode("utf-8")
    start = xml.find('meta:name="PICARD">')
    if start < 0:
        raise ValueError("no PICARD meta:user-defined field in meta.xml")
    start += len('meta:name="PICARD">')
    end = xml.find("</meta:user-defined>", start)
    if end < 0:
        raise ValueError("malformed PICARD meta field")
    raw = xml[start:end]
    return raw.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


class OdtMetaAdapter(Adapter):
    """Store chunks in ODT meta.xml user-defined fields."""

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
            tags={"substrate": "odt-meta-xml", "format": "odt"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.odt"
            path.write_bytes(_build_odt(encoded_chunk))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"odtmeta://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("odtmeta://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_payload(data)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("odtmeta://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"odtmeta://{f}")
            for f in self._dir.glob("*.odt")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.odt"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
