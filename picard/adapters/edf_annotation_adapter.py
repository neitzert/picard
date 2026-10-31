"""EDF+ annotation adapter -- stores chunks in EDF+ TAL annotation signal."""
from __future__ import annotations

import json
import os
import uuid
import struct
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "edf-annotation"


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


import struct
def _write(path: Path, encoded_chunk: str) -> None:
    # Minimal EDF+ file with annotation signal
    # EDF header: 256 bytes fixed + 256 bytes per signal
    num_signals = 1
    num_data_records = 1
    duration = 1
    label = b"EDF Annotations".ljust(16)
    transducer = b" " * 80
    phys_dim = b" " * 8
    phys_min = b"-32768  "
    phys_max = b"32767   "
    dig_min = b"-32768  "
    dig_max = b"32767   "
    prefilter = b" " * 80
    # TAL: onset+duration+annotation+NUL
    tal = f"+0\x14\x14{encoded_chunk}\x14\x00".encode("utf-8")
    num_samples = max(1, (len(tal) + 1) // 2)
    ns_str = str(num_samples).encode().ljust(8)
    header_fixed = (
        b"0       " +                    # version
        b"PICARD          " +            # local patient
        b"PICARD          " +            # local recording
        b"01.01.01" +                    # startdate
        b"00.00.00" +                    # starttime
        str(256 + 256 * num_signals).encode().ljust(8) +  # header bytes
        b"EDF+C" + b" " * 39 +          # reserved
        str(num_data_records).encode().ljust(8) +
        str(duration).encode().ljust(8) +
        str(num_signals).encode().ljust(4)
    )
    signal_header = label + transducer + phys_dim + phys_min + phys_max + dig_min + dig_max + prefilter + ns_str + b" " * 32
    data = tal + b"\x00" * (num_samples * 2 - len(tal))
    path.write_bytes(header_fixed + signal_header + data[:num_samples * 2])


def _read(path: Path) -> str:
    data = path.read_bytes()
    # Find header bytes count
    hdr_bytes = int(data[184:192].strip())
    signal_data = data[hdr_bytes:]
    raw = signal_data.replace(b"\x14", b"\n").decode("utf-8", errors="replace")
    # Find annotation after +0


    parts = raw.split("\n")
    for i, p in enumerate(parts):
        if p.startswith("+0") and i + 1 < len(parts) and i + 2 < len(parts):
            chunk = parts[i + 2].rstrip("\x00 ")
            if chunk:
                return chunk
    return signal_data.decode("utf-8", errors="replace").split("\x14\x14", 1)[-1].split("\x14")[0]


class EdfAnnotationAdapter(Adapter):
    def __init__(self, output_dir: str | Path | None = None) -> None:
        self._dir = Path(output_dir or os.path.expanduser("~/.picard/science/edf-annotation"))
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "edf-plus-tal-annotation", "format": "edf"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        fid = _chunk_fid(encoded_chunk)
        path = self._dir / f"{fid}.edf"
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
        for f in self._dir.glob("*.edf"):
            if manifest_id in f.stem:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
        return refs

    async def health_check(self) -> bool:
        return self._dir.is_dir()
