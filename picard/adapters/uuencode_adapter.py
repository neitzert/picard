"""UUencode file adapter -- stores chunks as UUencoded data files.

UUencode wraps binary data in printable ASCII. Each chunk is UUencoded
and stored in a carrier file.
Carrier files: ~/.picard/stego/uuencode/.
"""
from __future__ import annotations

import json
import uu
import uuid
from io import BytesIO
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "uuencode"
_STORE = Path.home() / ".picard" / "stego" / "uuencode"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _uuencode(data: bytes, name: str) -> bytes:
    src = BytesIO(data)
    dst = BytesIO()
    uu.encode(src, dst, name)
    return dst.getvalue()


def _uudecode(data: bytes) -> bytes:
    src = BytesIO(data)
    dst = BytesIO()
    uu.decode(src, dst)
    return dst.getvalue()


class UuencodeAdapter(Adapter):

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=True,
            tags={"substrate": "uuencoded-file"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_id = uuid.uuid4().hex
        _STORE.mkdir(parents=True, exist_ok=True)
        path = _STORE / f"{manifest_id}_{chunk_id}.uu"
        uu_data = _uuencode(encoded_chunk.encode("utf-8"), chunk_id)
        path.write_bytes(uu_data)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path), "chunk_id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        uu_data = Path(loc["path"]).read_bytes()
        return _uudecode(uu_data).decode("utf-8")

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
        for f in _STORE.glob(f"{manifest_id}_*.uu"):
            chunk_id = f.stem.split("_", 1)[-1]
            refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f), "chunk_id": chunk_id})))
        return refs

    async def health_check(self) -> bool:
        try:
            _STORE.mkdir(parents=True, exist_ok=True)
            return True
        except Exception:
            return False
