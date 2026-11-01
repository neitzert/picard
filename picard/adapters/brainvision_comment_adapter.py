"""BrainVision header adapter -- stores chunks as comment lines in .vhdr files."""
from __future__ import annotations

import json
import os
import uuid

from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "brainvision-comment"
_API_DOCS_URL  = "https://www.brainproducts.com/support-resources/brainvision-core-data-format-1-0/"
_API_VERSION   = "1.0"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:76cc6d08dd22d715"
_AUTH_TYPE     = "none"


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


def _write(path: Path, encoded_chunk: str) -> None:
    content = "\n".join([
        "Brain Vision Data Exchange Header File Version 1.0",
        f"; PICARD:{encoded_chunk}",
        "",
        "[Common Infos]",
        "Codepage=UTF-8",
        "DataFile=picard.eeg",
        "MarkerFile=picard.vmrk",
        "DataFormat=BINARY",
        "DataOrientation=MULTIPLEXED",
        "NumberOfChannels=1",
        "DataPoints=0",
        "SamplingInterval=1000",
    ])
    path.write_text(content, encoding="utf-8")


def _read(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("; PICARD:"):
            return line[9:]
    raise KeyError("PICARD comment not found")


class BrainVisionCommentAdapter(Adapter):
    def __init__(self, output_dir: str | Path | None = None) -> None:
        self._dir = Path(output_dir or os.path.expanduser("~/.picard/science/brainvision-comment"))
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "brainvision-vhdr-comment", "format": "brainvision"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        fid = _chunk_fid(encoded_chunk)
        path = self._dir / f"{fid}.vhdr"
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
        for f in self._dir.glob("*.vhdr"):
            if manifest_id in f.stem:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
        return refs

    async def health_check(self) -> bool:
        return self._dir.is_dir()
