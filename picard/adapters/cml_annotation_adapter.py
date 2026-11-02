"""CML annotation adapter -- stores chunks in CML <metaData> elements."""
from __future__ import annotations

import json
import os
import uuid

from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "cml-annotation"
_API_DOCS_URL  = "http://www.xml-cml.org/schema"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:0a3a351f6525a0cb"
_AUTH_TYPE     = "none"


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


def _write(path: Path, encoded_chunk: str) -> None:
    content = f'''<?xml version="1.0" encoding="UTF-8"?>
<molecule xmlns="http://www.xml-cml.org/schema" id="picard">
  <metaData name="picard:chunk" content="{encoded_chunk}"/>
</molecule>
'''
    path.write_text(content, encoding="utf-8")


def _read(path: Path) -> str:
    import xml.etree.ElementTree as ET  # nosemgrep: python.lang.security.use-defused-xml.use-defused-xml (ET imported to build elements only; untrusted XML is parsed with defusedxml)
    from defusedxml import ElementTree as DET
    tree = DET.parse(str(path))
    ns = {"c": "http://www.xml-cml.org/schema"}
    for md in tree.findall(".//c:metaData", ns) + tree.findall(".//metaData"):
        if md.get("name") == "picard:chunk":
            return md.get("content", "")
    raise KeyError("picard:chunk metadata not found")


class CmlAnnotationAdapter(Adapter):
    def __init__(self, output_dir: str | Path | None = None) -> None:
        self._dir = Path(output_dir or os.path.expanduser("~/.picard/science/cml-annotation"))
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "cml-metadata-element", "format": "cml"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        fid = _chunk_fid(encoded_chunk)
        path = self._dir / f"{fid}.cml"
        _write(path, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        return _read(Path(json.loads(ref.location)["path"]))

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(json.loads(ref.location)["path"])
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for f in self._dir.glob("*.cml"):
            if manifest_id in f.stem:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
        return refs

    async def health_check(self) -> bool:
        return self._dir.is_dir()
