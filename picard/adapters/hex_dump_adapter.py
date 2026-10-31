"""Hex dump adapter -- stores chunks as Intel HEX-formatted records.

Intel HEX (IHEX) is used in firmware distribution; each data record holds
up to 255 bytes. Chunk is stored as a single data record file.
Carrier files: ~/.picard/stego/hex-dump/.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "hex-dump"
_STORE = Path.home() / ".picard" / "stego" / "hex-dump"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _ihex_record(data: bytes, address: int = 0) -> str:
    length = len(data)
    checksum = (-(length + (address >> 8) + (address & 0xFF) + sum(data))) & 0xFF
    return f":{length:02X}{address:04X}00{data.hex().upper()}{checksum:02X}"


def _ihex_encode(data: bytes) -> str:
    records = []
    for i in range(0, len(data), 255):
        records.append(_ihex_record(data[i:i + 255], i))
    records.append(":00000001FF")
    return "\n".join(records)


def _ihex_decode(text: str) -> bytes:
    result = bytearray()
    for line in text.splitlines():
        if not line.startswith(":"):
            continue
        record_type = int(line[7:9], 16)
        if record_type != 0:
            continue
        byte_count = int(line[1:3], 16)
        data_hex = line[9:9 + byte_count * 2]
        result.extend(bytes.fromhex(data_hex))
    return bytes(result)


class HexDumpAdapter(Adapter):

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=True,
            tags={"substrate": "intel-hex-firmware-format"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_id = uuid.uuid4().hex
        _STORE.mkdir(parents=True, exist_ok=True)
        path = _STORE / f"{manifest_id}_{chunk_id}.hex"
        ihex = _ihex_encode(encoded_chunk.encode("utf-8"))
        path.write_text(ihex, encoding="ascii")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path), "chunk_id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        text = Path(loc["path"]).read_text(encoding="ascii")
        return _ihex_decode(text).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        p = Path(loc["path"])
        if p.exists():
            p.unlink()
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not _STORE.exists():
            return []
        refs = []
        for f in _STORE.glob(f"{manifest_id}_*.hex"):
            chunk_id = f.stem.split("_", 1)[-1]
            refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f), "chunk_id": chunk_id})))
        return refs

    async def health_check(self) -> bool:
        try:
            _STORE.mkdir(parents=True, exist_ok=True)
            return True
        except Exception:
            return False
