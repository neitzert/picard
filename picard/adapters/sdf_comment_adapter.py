"""SDF/MDL molfile comment adapter -- stores chunks in the molfile comment line (line 3)."""
from __future__ import annotations

import json
import os
import uuid

from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "sdf-comment"
_API_DOCS_URL  = "https://discover.3ds.com/sites/default/files/2020-08/biovia_ctfileformats_2020.pdf"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:80801c00b574d9f9"
_AUTH_TYPE     = "none"


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


def _write(path: Path, encoded_chunk: str) -> None:
    lines = [
        "PICARD",
        "  PICARD  00000000",
        encoded_chunk[:80],
        "  0  0  0  0  0  0  0  0  0  0  0  0",
        "M  END",
        "$$$$",
        "",
    ]
    path.write_text("\n".join(lines), encoding="ascii")


def _read(path: Path) -> str:
    lines = path.read_text(encoding="ascii").splitlines()
    if len(lines) >= 3:
        return lines[2].strip()
    return ""  


class SdfCommentAdapter(Adapter):
    def __init__(self, output_dir: str | Path | None = None) -> None:
        self._dir = Path(output_dir or os.path.expanduser("~/.picard/science/sdf-comment"))
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "sdf-molfile-comment", "format": "sdf"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        fid = _chunk_fid(encoded_chunk)
        path = self._dir / f"{fid}.sdf"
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
        for f in self._dir.glob("*.sdf"):
            if manifest_id in f.stem:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
        return refs

    async def health_check(self) -> bool:
        return self._dir.is_dir()
