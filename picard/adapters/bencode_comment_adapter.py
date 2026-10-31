"""Bencode (BitTorrent encoding) adapter -- stores chunks in bencode string values.

Stores chunk as a bencode string inside a bencoded dict, written to a .torrent-like file.
Carrier files: ~/.picard/stego/bencode-comment/.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "bencode-comment"
_STORE = Path.home() / ".picard" / "stego" / "bencode-comment"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _bencode_str(s: str) -> bytes:
    b = s.encode("utf-8")
    return f"{len(b)}:".encode() + b


def _bencode_dict(d: dict) -> bytes:
    result = b"d"
    for k in sorted(d.keys()):
        result += _bencode_str(k) + _bencode_str(d[k])
    result += b"e"
    return result


def _bdecode_str(data: bytes, pos: int) -> tuple[str, int]:
    colon = data.index(b":", pos)
    length = int(data[pos:colon])
    start = colon + 1
    end = start + length
    return data[start:end].decode("utf-8"), end


def _bdecode_dict(data: bytes) -> dict:
    result = {}
    assert data[0:1] == b"d"
    pos = 1
    while data[pos:pos+1] != b"e":
        key, pos = _bdecode_str(data, pos)
        val, pos = _bdecode_str(data, pos)
        result[key] = val
    return result


class BencodeCommentAdapter(Adapter):

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=True,
            tags={"substrate": "bencode-string-field"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_id = uuid.uuid4().hex
        _STORE.mkdir(parents=True, exist_ok=True)
        path = _STORE / f"{manifest_id}_{chunk_id}.bencode"
        doc = {"chunk": encoded_chunk, "id": chunk_id, "manifest": manifest_id}
        path.write_bytes(_bencode_dict(doc))
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path), "chunk_id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        data = Path(loc["path"]).read_bytes()
        doc = _bdecode_dict(data)
        return doc["chunk"]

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
        for f in _STORE.glob(f"{manifest_id}_*.bencode"):
            chunk_id = f.stem.split("_", 1)[-1]
            refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f), "chunk_id": chunk_id})))
        return refs

    async def health_check(self) -> bool:
        try:
            _STORE.mkdir(parents=True, exist_ok=True)
            return True
        except Exception:
            return False
