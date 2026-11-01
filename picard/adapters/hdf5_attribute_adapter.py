from __future__ import annotations

"""HDF5 attribute adapter -- stores chunks as string attributes on HDF5 root group. Requires h5py."""

import json
import os
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "hdf5-attribute"
_API_DOCS_URL  = "https://docs.hdfgroup.org/hdf5/"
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


class Hdf5AttributeAdapter(Adapter):
    def __init__(self, output_dir: str | Path | None = None) -> None:
        self._dir = Path(output_dir or os.path.expanduser("~/.picard/science/hdf5-attribute"))
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_536,
            persistent=True,
            ordered=False,
            tags={"substrate": "hdf5-string-attribute", "format": "hdf5"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import h5py
        fid = _chunk_fid(encoded_chunk)
        path = self._dir / f"{fid}.h5"
        with h5py.File(str(path), "w") as f:
            f.attrs["picard_chunk"] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import h5py
        path = Path(json.loads(ref.location)["path"])
        with h5py.File(str(path), "r") as f:
            return str(f.attrs["picard_chunk"])

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(json.loads(ref.location)["path"])
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for f in self._dir.glob("*.h5"):
            if manifest_id in f.stem:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
        return refs

    async def health_check(self) -> bool:
        try:
            import h5py
            return self._dir.is_dir()
        except ImportError:
            return False
