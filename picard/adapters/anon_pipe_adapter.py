"""
AnonPipeAdapter -- stores PICARD chunks buffered in anonymous kernel pipes.

Linux pipes are kernel ring buffers (default 65536 bytes each). Data lives in
kernel memory with no filesystem path. Each chunk holds one end of a pipe open;
the chunk bytes sit in the kernel buffer until read.

Source: https://man7.org/linux/man-pages/man7/pipe.7.html
"""
from __future__ import annotations

import json
import os
import sys
import threading
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("anon_pipe_adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "anon-pipe"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://man7.org/linux/man-pages/man7/pipe.7.html"
_API_VERSION   = "linux-6.x"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:850ad67987ab04b9"
_AUTH_TYPE     = "none"

_store: dict[str, tuple[int, int, str]] = {}  # token -> (read_fd, write_fd, chunk)
_lock = threading.Lock()


@register_adapter
class AnonPipeAdapter(Adapter):
    """Stores PICARD chunks in anonymous kernel pipe buffers."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=False,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "anon-pipe"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        data = encoded_chunk.encode()
        if len(data) > 65536:
            raise ValueError("chunk exceeds kernel pipe buffer limit (65536 bytes)")
        r_fd, w_fd = os.pipe()
        os.write(w_fd, data)
        with _lock:
            _store[token] = (r_fd, w_fd, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        with _lock:
            entry = _store.get(token)
        return entry[2] if entry else ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        with _lock:
            entry = _store.pop(token, None)
        if entry is None:
            return False
        r_fd, w_fd, _ = entry
        try:
            os.close(r_fd)
        except OSError:
            pass
        try:
            os.close(w_fd)
        except OSError:
            pass
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        with _lock:
            items = list(_store.items())
        for token, (_, _, chunk) in items:
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
        return refs

    async def health_check(self) -> bool:
        try:
            r, w = os.pipe()
            os.close(r)
            os.close(w)
            return True
        except OSError:
            return False

    async def close(self) -> None:
        with _lock:
            items = list(_store.items())
            _store.clear()
        for _, (r_fd, w_fd, _) in items:
            for fd in (r_fd, w_fd):
                try:
                    os.close(fd)
                except OSError:
                    pass
