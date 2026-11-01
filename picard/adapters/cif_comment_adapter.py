"""CIF comment adapter -- stores chunks as # comment lines in Crystallographic Information Files."""
from __future__ import annotations

import json
import os
import uuid

from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "cif-comment"
_API_DOCS_URL  = "https://www.iucr.org/resources/cif/spec/version1.1"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


def _write(path: Path, encoded_chunk: str) -> None:
    lines = [f"# PICARD:{encoded_chunk[i:i+72]}" for i in range(0, len(encoded_chunk), 72)]
    lines = ["data_PICARD"] + lines + ["_cell_length_a 10.000"]
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def _read(path: Path) -> str:
    parts = []
    for line in path.read_text(encoding="ascii").splitlines():
        if line.startswith("# PICARD:"):
            parts.append(line[9:])
    return "".join(parts)


class CifCommentAdapter(Adapter):
    def __init__(self, output_dir: str | Path | None = None) -> None:
        self._dir = Path(output_dir or os.path.expanduser("~/.picard/science/cif-comment"))
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "cif-comment-line", "format": "cif"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        fid = _chunk_fid(encoded_chunk)
        path = self._dir / f"{fid}.cif"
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
        for f in self._dir.glob("*.cif"):
            if manifest_id in f.stem:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
        return refs

    async def health_check(self) -> bool:
        return self._dir.is_dir()
