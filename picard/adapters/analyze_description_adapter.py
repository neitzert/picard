"""ANALYZE 7.5 description adapter -- stores chunks in the ANALYZE 7.5 header descrip field (80 bytes)."""
from __future__ import annotations

import json
import os
import uuid
import struct
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "analyze-description"
_API_DOCS_URL  = "https://nifti.nimh.nih.gov/nifti1/documentation/nifti1fields/nifti1fields_pages/analyze75.html"
_API_VERSION   = "7.5"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


import struct
def _write(path: Path, encoded_chunk: str) -> None:
    header = bytearray(348)
    struct.pack_into("<I", header, 0, 348)
    descrip = encoded_chunk[:80].encode("ascii", errors="replace")
    header[148:148 + len(descrip)] = descrip
    struct.pack_into("<8h", header, 40, 3, 1, 1, 1, 1, 1, 1, 1)
    struct.pack_into("<h", header, 70, 2)
    struct.pack_into("<h", header, 72, 8)
    struct.pack_into("<8f", header, 76, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0)
    path.write_bytes(bytes(header))


def _read(path: Path) -> str:
    data = path.read_bytes()
    return data[148:228].rstrip(b"\x00").decode("ascii", errors="replace")


class AnalyzeDescriptionAdapter(Adapter):
    def __init__(self, output_dir: str | Path | None = None) -> None:
        self._dir = Path(output_dir or os.path.expanduser("~/.picard/science/analyze-description"))
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=80,
            persistent=True,
            ordered=False,
            tags={"substrate": "analyze75-descrip-field", "format": "analyze75"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        fid = _chunk_fid(encoded_chunk)
        path = self._dir / f"{fid}.hdr"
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
        for f in self._dir.glob("*.hdr"):
            if manifest_id in f.stem:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
        return refs

    async def health_check(self) -> bool:
        return self._dir.is_dir()
