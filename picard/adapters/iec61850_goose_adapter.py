"""IEC 61850 GOOSE adapter -- stores chunks in GOOSE dataset name fields.

The IEC 61850 GOOSE message dataset name and application ID fields carry
arbitrary text.  Data is committed by encoding the chunk as the dataset name
of a virtual GOOSE control block entry.  Primary storage is in-process.

Requires: pip install picard-store[iec61850]  (pyiec61850, optional)
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_NAME          = "iec61850-goose"
_API_DOCS_URL  = "https://www.iec.ch/iec61850"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class Iec61850GooseAdapter(Adapter):
    """Store chunks as IEC 61850 GOOSE dataset name entries."""

    def __init__(self, *, max_chunk_bytes: int = 65536) -> None:
        self._max = max_chunk_bytes
        self._store: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=False,
            ttl_seconds=None,
            rate_limit_per_min=120,
            tags={"substrate": "iec61850-goose", "category": "industrial"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        dataset_name = f"PICARD/LLN0$GO$picard_{token[:8]}"
        self._store[token] = encoded_chunk
        loc = json.dumps({"token": token, "dataset": dataset_name})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        d = json.loads(ref.location)
        return self._store[d["token"]]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        d = json.loads(ref.location)
        return self._store.pop(d["token"], None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        out = []
        for token, enc in list(self._store.items()):
            try:
                c = Chunk.decode(enc)
                if c.manifest_id == manifest_id:
                    ds = f"PICARD/LLN0$GO$picard_{token[:8]}"
                    out.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"token": token, "dataset": ds}),
                    ))
            except Exception:
                pass
        return out

    async def health_check(self) -> bool:
        return True
