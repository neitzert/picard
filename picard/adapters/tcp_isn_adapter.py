"""
TcpIsnAdapter -- stores PICARD chunks encoded in TCP Initial Sequence Numbers.

TCP ISN (Initial Sequence Number) is a 32-bit value selected at connection
start. This adapter encodes short chunk hashes into ISN-range values and
stores the full chunk in an in-process index. The ISN range (1..2^32-1)
serves as the addressing space; this is a metadata/commitment substrate.

Source: https://www.rfc-editor.org/rfc/rfc9293
"""
from __future__ import annotations

import hashlib
import json
import socket
import struct
import sys
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("tcp_isn_adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "tcp-isn"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc9293"
_API_VERSION   = "RFC-9293"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"

_store: dict[str, tuple[int, str]] = {}  # token -> (isn, chunk)


def _chunk_to_isn(encoded_chunk: str) -> int:
    digest = hashlib.sha256(encoded_chunk.encode()).digest()
    return (struct.unpack(">I", digest[:4])[0] | 1) & 0xFFFFFFFF


@register_adapter
class TcpIsnAdapter(Adapter):
    """Stores PICARD chunks indexed by TCP ISN-derived address in-process."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=False,
            ordered=False, rate_limit_per_min=120,
            tags={"substrate": "tcp-isn"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        isn   = _chunk_to_isn(encoded_chunk)
        _store[token] = (isn, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token, "isn": isn}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        entry = _store.get(token)
        return entry[1] if entry else ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        return _store.pop(token, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, (isn, chunk) in list(_store.items()):
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token, "isn": isn})))
        return refs

    async def health_check(self) -> bool:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.close()
            return True
        except OSError:
            return False

    async def close(self) -> None:
        _store.clear()
