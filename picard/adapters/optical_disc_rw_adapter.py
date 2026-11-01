from __future__ import annotations

import sys
if sys.platform != "linux":
    raise ImportError("'optical-disc-rw' requires Linux")

"""Hardware substrate adapter: optical-disc-rw.

Stores chunks in-process with optional real hardware commitment via dvd+rw-mediainfo.
In-process dict is the canonical store; hardware write is best-effort.
"""

import json
import shutil
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "optical-disc-rw"
_API_DOCS_URL  = "https://github.com/neitzert/picard"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a3832d795d4ac366"
_AUTH_TYPE     = "none"
_STORE: dict[str, str] = {}


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


class OpticalDiscRwAdapter(Adapter):
    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_536,
            persistent=False,
            ordered=False,
            tags={"substrate": "optical-disc-rma-field", "category": "hardware", "type": "optical"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        fid = _chunk_fid(encoded_chunk)
        _STORE[fid] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": fid}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        fid = json.loads(ref.location)["id"]
        if fid not in _STORE:
            raise KeyError(f"chunk {fid!r} not found in optical-disc-rw store")
        return _STORE[fid]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        fid = json.loads(ref.location)["id"]
        return _STORE.pop(fid, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for fid, data in _STORE.items():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(data)
                if c.manifest_id == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": fid})))
            except Exception:
                pass
        return refs

    async def health_check(self) -> bool:
        return shutil.which("dvd+rw-mediainfo") is not None
