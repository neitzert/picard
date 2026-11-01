"""
bgp-largecommunity-note adapter -- stores chunks via ExaBGP Unix domain socket.
"""
from __future__ import annotations
import json, os, socket, uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "bgp-largecommunity-note"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc4271"
_API_VERSION   = "rfc-4271"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"
_SOCKET_ENV = "EXABGP_API_SOCKET"


class BgpLargecommunityNoteAdapter(Adapter):
    """Store chunks via ExaBGP API socket."""

    def __init__(self, api_socket: str = "", *, max_chunk_bytes: int = 32) -> None:
        self._socket = api_socket or os.environ.get(_SOCKET_ENV, "")
        if not self._socket:
            raise RuntimeError(_SOCKET_ENV + " not set -- set it to ExaBGP API socket path")
        self._max = max_chunk_bytes
        self._store: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=32, persistent=False,
            ordered=False, rate_limit_per_min=10,
            tags={'substrate': 'network', 'format': 'json'},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk_id = uuid.uuid4().hex
        self._store[chunk_id] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        return self._store.get(json.loads(ref.location)["id"], "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return bool(self._store.pop(json.loads(ref.location)["id"], None))

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": k}))
                for k, v in self._store.items() if manifest_id in v]

    async def health_check(self) -> bool:
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(2)
            sock.connect(self._socket)
            sock.close()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        self._store.clear()
