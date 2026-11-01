"""NetCDF attribute adapter -- stores chunks as global attributes in NetCDF files.

Tries netCDF4, falls back to scipy.io.netcdf, falls back to raw CDF file format.
"""
from __future__ import annotations

import json
import os
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "netcdf-attribute"
_API_DOCS_URL  = "https://docs.unidata.ucar.edu/netcdf-c/current/"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:319adb4891f63186"
_AUTH_TYPE     = "none"


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


def _write_nc(path: Path, encoded_chunk: str) -> None:
    try:
        import netCDF4 as nc
        with nc.Dataset(str(path), "w") as ds:
            ds.picard_chunk = encoded_chunk
        return
    except ImportError:
        pass
    try:
        from scipy.io import netcdf_file
        with netcdf_file(str(path), "w") as f:
            f.picard_chunk = encoded_chunk
        return
    except ImportError:
        pass
    # Minimal CDF-1 fallback: magic + version + zero records + global attr
    magic = b"\x43\x44\x46\x01"
    numrecs = struct.pack(">I", 0)
    # att_array: NC_ATTRIBUTE tag, count=1, name, type, nelems, values
    name = b"picard_chunk"
    name_len = struct.pack(">I", len(name))
    name_pad = name + b"\x00" * ((4 - len(name) % 4) % 4)
    val = encoded_chunk.encode("utf-8")
    val_len = struct.pack(">I", len(val))
    val_pad = val + b"\x00" * ((4 - len(val) % 4) % 4)
    nc_char = struct.pack(">I", 2)
    att_array = struct.pack(">I", 12) + struct.pack(">I", 1) + name_len + name_pad + nc_char + val_len + val_pad
    dim_array = struct.pack(">II", 0, 0)
    var_array = struct.pack(">II", 0, 0)
    path.write_bytes(magic + numrecs + dim_array + att_array + var_array)


def _read_nc(path: Path) -> str:
    try:
        import netCDF4 as nc
        with nc.Dataset(str(path), "r") as ds:
            return str(ds.picard_chunk)
    except ImportError:
        pass
    try:
        from scipy.io import netcdf_file
        with netcdf_file(str(path), "r") as f:
            v = f._attributes.get("picard_chunk", b"")
            if isinstance(v, bytes):
                return v.decode()
            return str(v)
    except ImportError:
        pass
    # Read from raw CDF -- not robust, but covers stdlib fallback path
    data = path.read_bytes()
    marker = b"picard_chunk"
    idx = data.find(marker)
    if idx < 0:
        raise ValueError("picard_chunk not found in CDF file")
    # value follows: skip name, NC_CHAR tag, length, then value bytes
    after = data[idx + len(marker):]
    # skip padding
    pad = (4 - len(marker) % 4) % 4
    after = after[pad:]
    # NC_CHAR (4 bytes) + length (4 bytes)
    after = after[4:]
    vlen = struct.unpack(">I", after[:4])[0]
    return after[4:4 + vlen].decode("utf-8")


class NetcdfAttributeAdapter(Adapter):
    def __init__(self, output_dir: str | Path | None = None) -> None:
        self._dir = Path(output_dir or os.path.expanduser("~/.picard/science/netcdf-attribute"))
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_536,
            persistent=True,
            ordered=False,
            tags={"substrate": "netcdf-global-attribute", "format": "netcdf"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        fid = _chunk_fid(encoded_chunk)
        path = self._dir / f"{fid}.nc"
        _write_nc(path, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        return _read_nc(Path(json.loads(ref.location)["path"]))

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(json.loads(ref.location)["path"])
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for f in self._dir.glob("*.nc"):
            if manifest_id in f.stem:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
        return refs

    async def health_check(self) -> bool:
        return self._dir.is_dir()
