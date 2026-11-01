"""NIfTI-1 description adapter -- stores chunks in the NIfTI-1 header descrip field (80 bytes).

Writes minimal NIfTI-1 .nii files.  Pure stdlib + struct.
"""
from __future__ import annotations

import json
import os
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "nifti-description"
_NIFTI1_MAGIC = b"n+1\x00"
_HEADER_SIZE   = 348
_API_DOCS_URL  = "https://nifti.nimh.nih.gov/nifti1/"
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


def _write_nifti(path: Path, encoded_chunk: str) -> None:
    header = bytearray(348)
    # sizeof_hdr = 348
    struct.pack_into("<I", header, 0, 348)
    # data_type (10 bytes at offset 4) -- leave blank
    # db_name (18 bytes at offset 14) -- leave blank
    # descrip (80 bytes at offset 148)
    descrip = encoded_chunk[:80].encode("ascii", errors="replace")
    header[148:148 + len(descrip)] = descrip
    # dim (8 x int16 at offset 40): dim[0]=0 (no data)
    struct.pack_into("<8h", header, 40, 0, 1, 1, 1, 1, 1, 1, 1)
    # datatype = 2 (uint8), bitpix = 8
    struct.pack_into("<h", header, 70, 2)
    struct.pack_into("<h", header, 72, 8)
    # pixdim (8 x float32 at offset 76)
    struct.pack_into("<8f", header, 76, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0)
    # vox_offset = 352 (right after header + 4-byte extension block)
    struct.pack_into("<f", header, 108, 352.0)
    # scl_slope=1, scl_inter=0
    struct.pack_into("<f", header, 112, 1.0)
    struct.pack_into("<f", header, 116, 0.0)
    # magic
    header[344:348] = _NIFTI1_MAGIC
    # Extension block (4 bytes, all zero = no extensions)
    path.write_bytes(bytes(header) + b"\x00\x00\x00\x00")


def _read_nifti(path: Path) -> str:
    data = path.read_bytes()
    if len(data) < 348:
        raise ValueError("File too small to be NIfTI-1")
    descrip = data[148:228].rstrip(b"\x00").decode("ascii", errors="replace")
    return descrip


class NiftiDescriptionAdapter(Adapter):
    def __init__(self, output_dir: str | Path | None = None) -> None:
        self._dir = Path(output_dir or os.path.expanduser("~/.picard/science/nifti-description"))
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=80,
            persistent=True,
            ordered=False,
            tags={"substrate": "nifti1-descrip-field", "format": "nifti"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        fid = _chunk_fid(encoded_chunk)
        path = self._dir / f"{fid}.nii"
        _write_nifti(path, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        return _read_nifti(Path(json.loads(ref.location)["path"]))

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(json.loads(ref.location)["path"])
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for f in self._dir.glob("*.nii"):
            if manifest_id in f.stem:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
        return refs

    async def health_check(self) -> bool:
        return self._dir.is_dir()
