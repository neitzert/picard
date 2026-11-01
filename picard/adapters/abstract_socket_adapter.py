"""
AbstractSocketAdapter -- stores PICARD chunks in the Linux abstract Unix socket namespace.

Abstract sockets (path starting with \\0) live in the kernel socket table and have no
filesystem path. Each chunk binds a daemon socket visible in /proc/net/unix as
@picard.<token>. Data lives in-process; the kernel socket is the commitment.

Source: https://man7.org/linux/man-pages/man7/unix.7.html
"""
from __future__ import annotations

import json
import os
import socket
import sys
import threading
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("abstract_socket_adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "abstract-socket"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://man7.org/linux/man-pages/man7/unix.7.html"
_API_VERSION   = "linux-6.x"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:74b4900f92ee0d4f"
_AUTH_TYPE     = "none"

_store: dict[str, tuple[socket.socket, str]] = {}
_lock = threading.Lock()


def _hold_socket(sock: socket.socket, stop_event: threading.Event) -> None:
    stop_event.wait()
    try:
        sock.close()
    except Exception:
        pass


@register_adapter
class AbstractSocketAdapter(Adapter):
    """Stores PICARD chunks in the Linux abstract Unix socket namespace."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=False,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "abstract-unix-socket"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        addr = f"\0picard.{token}"
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.bind(addr)
        sock.listen(1)
        stop = threading.Event()
        t = threading.Thread(target=_hold_socket, args=(sock, stop), daemon=True)
        t.start()
        with _lock:
            _store[token] = (sock, encoded_chunk, stop)  # type: ignore[assignment]
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        with _lock:
            entry = _store.get(token)
        if entry is None:
            return ""
        return entry[1]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        with _lock:
            entry = _store.pop(token, None)
        if entry is None:
            return False
        _, _, stop = entry
        stop.set()
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        with _lock:
            items = list(_store.items())
        for token, (_, chunk, _) in items:
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
        return refs

    async def health_check(self) -> bool:
        try:
            token = uuid.uuid4().hex
            addr = f"\0picard.hc.{token}"
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.bind(addr)
            s.close()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        with _lock:
            items = list(_store.items())
            _store.clear()
        for _, (sock, _, stop) in items:
            stop.set()
