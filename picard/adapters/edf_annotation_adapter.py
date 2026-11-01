from __future__ import annotations

"""EDF+ annotation adapter -- stores chunks in EDF+ annotation (TAL) signal. Pure stdlib."""

import json
import os
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "edf-annotation"
_API_DOCS_URL  = "https://www.edfplus.info/specs/edfplus.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"
_TAL_START = b"+0" + bytes([0x14, 0x14])
_TAL_SEP = bytes([0x14])
_TAL_END = bytes([0x00])


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


def _write(path: Path, encoded_chunk: str) -> None:
    tal = _TAL_START + encoded_chunk.encode("utf-8") + _TAL_SEP + _TAL_END
    num_samples = max(1, (len(tal) + 1) // 2 + 1)
    tal_padded = tal + bytes(num_samples * 2 - len(tal))

    num_signals = 1
    num_data_records = 1
    header_bytes = 256 + 256 * num_signals

    header = (
        b"0       "
        + b"PICARD                                                                          "[:80]
        + b"PICARD                                                                          "[:80]
        + b"01.01.01"
        + b"00.00.00"
        + str(header_bytes).encode().ljust(8)[:8]
        + b"EDF+C" + b" " * 39
        + str(num_data_records).encode().ljust(8)[:8]
        + b"1       "
        + str(num_signals).encode().ljust(4)[:4]
    )
    signal_header = (
        b"EDF Annotations "
        + b" " * 80
        + b" " * 8
        + b"-32768  "
        + b"32767   "
        + b"-32768  "
        + b"32767   "
        + b" " * 80
        + str(num_samples).encode().ljust(8)[:8]
        + b" " * 32
    )
    path.write_bytes(header + signal_header + tal_padded)


def _read(path: Path) -> str:
    data = path.read_bytes()
    hdr_bytes_raw = data[184:192].strip()
    try:
        hdr_bytes = int(hdr_bytes_raw)
    except (ValueError, TypeError):
        hdr_bytes = 512
    signal_data = data[hdr_bytes:]
    idx = signal_data.find(_TAL_START)
    if idx >= 0:
        rest = signal_data[idx + len(_TAL_START):]
        end = rest.find(_TAL_SEP)
        if end >= 0:
            return rest[:end].decode("utf-8", errors="replace")
    return ""


class EdfAnnotationAdapter(Adapter):
    def __init__(self, output_dir: str | Path | None = None) -> None:
        self._dir = Path(output_dir or os.path.expanduser("~/.picard/science/edf-annotation"))
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_536,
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
