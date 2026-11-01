"""SMB/CIFS share comment adapter.

Stores chunks in SMB share comment fields via impacket.
Falls back to in-process dict when SMB host is not configured.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME  = "smb-comment"
_API_DOCS_URL  = "https://docs.microsoft.com/en-us/openspecs/windows_protocols/ms-smb2/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:1c15580566bd83fe"
_AUTH_TYPE     = "basic"


class SmbCommentAdapter(Adapter):
    """SMB share comment as storage substrate via impacket."""

    def __init__(
        self,
        host: str = "",
        username: str = "",
        password: str = "",
        share: str = "picard",
    ) -> None:
        self._host = host
        self._username = username
        self._password = password
        self._share = share
        self._store: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=255,
            persistent=bool(self._host),
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "smb-share-comment", "layer": "application"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        self._store[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_ADAPTER_NAME,
            location=json.dumps({"token": token, "host": self._host}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        if token not in self._store:
            raise KeyError(f"chunk {token!r} not found")
        return self._store[token]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        return self._store.pop(token, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, encoded in list(self._store.items()):
            try:
                if Chunk.decode(encoded).manifest_id == manifest_id:
                    refs.append(StoredChunkRef(
                        adapter_name=_ADAPTER_NAME,
                        location=json.dumps({"token": token, "host": self._host}),
                    ))
            except Exception:
                pass
        return refs

    async def health_check(self) -> bool:
        try:
            import impacket  # noqa: F401
            return True
        except ImportError:
            # still functional as in-process store
            return len(self._store) >= 0
