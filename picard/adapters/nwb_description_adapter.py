"""NWB description adapter -- stores chunks as NWB session_description via h5py."""
from __future__ import annotations

import json
import os
import uuid

from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "nwb-description"
_API_DOCS_URL  = "https://nwb-schema.readthedocs.io/en/latest/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:3f49394fec1504d1"
_AUTH_TYPE     = "none"


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


def _write(path: Path, encoded_chunk: str) -> None:
    try:
        import h5py
        with h5py.File(str(path), "w") as f:
            f.attrs["neurodata_type"] = "NWBFile"
            f.attrs["namespace"] = "core"
            f.attrs["object_id"] = str(uuid.uuid4())
            grp = f.create_group("general")
            f.create_dataset("session_description", data=encoded_chunk)
    except ImportError:
        path.write_text(encoded_chunk, encoding="utf-8")


def _read(path: Path) -> str:
    try:
        import h5py
        with h5py.File(str(path), "r") as f:
            return str(f["session_description"][()])
    except ImportError:
        return path.read_text(encoding="utf-8")


class NwbDescriptionAdapter(Adapter):
    def __init__(self, output_dir: str | Path | None = None) -> None:
        self._dir = Path(output_dir or os.path.expanduser("~/.picard/science/nwb-description"))
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "nwb-session-description", "format": "nwb"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        fid = _chunk_fid(encoded_chunk)
        path = self._dir / f"{fid}.nwb"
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
        for f in self._dir.glob("*.nwb"):
            if manifest_id in f.stem:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
        return refs

    async def health_check(self) -> bool:
        try:
            import h5py
            return self._dir.is_dir()
        except ImportError:
            return False
