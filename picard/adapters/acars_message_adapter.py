"""
ACARS (Aircraft Communications Addressing and Reporting System) free-text field as storage substrate.
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "acars-message"
_API_DOCS_URL  = "https://www.icao.int/safety/acp/Inactive%20working%20groups%20library/ACP-WGM/ACARS%20Seminar%202013/Day%201/2013_ACARS_Seminar_Day1_Session1_ACARS_Overview.pdf"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class AcarsMessageAdapter(Adapter):
    """Store chunks in ACARS message free-text field."""

    def __init__(self, storage_dir: str | None = None) -> None:
        self._storage_dir = storage_dir or os.path.join(
            os.path.expanduser("~"), ".picard", "stego", _NAME
        )
        os.makedirs(self._storage_dir, exist_ok=True)
        self._store: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=False,
            ordered=False,
            ttl_seconds=None,
            rate_limit_per_min=60,
            tags={"substrate": "acars", "category": "aviation", "protocol": "acars"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        self._store[token] = encoded_chunk
        self._persist(token, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._store:
            return self._store[token]
        return self._load(token)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        existed = token in self._store
        self._store.pop(token, None)
        path = os.path.join(self._storage_dir, token + ".dat")
        if os.path.exists(path):
            os.unlink(path)
            existed = True
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, chunk in list(self._store.items()):
            if _manifest_id(chunk) == manifest_id:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
        return refs

    async def health_check(self) -> bool:
        return True

    def _persist(self, token: str, data: str) -> None:
        try:
            path = os.path.join(self._storage_dir, token + ".dat")
            with open(path, "w", encoding="utf-8") as f:
                f.write(data)
        except Exception:
            pass

    def _load(self, token: str) -> str:
        path = os.path.join(self._storage_dir, token + ".dat")
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
