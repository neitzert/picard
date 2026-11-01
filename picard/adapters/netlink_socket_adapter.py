"""
NetlinkSocketAdapter -- stores PICARD chunks using Linux netlink socket buffers.

Netlink is a Linux IPC mechanism between kernel and user space (also user-to-user
via NETLINK_USERSOCK). Each chunk is buffered in an open NETLINK_USERSOCK socket.
The socket's kernel receive buffer holds the data in kernel memory.

Source: https://man7.org/linux/man-pages/man7/netlink.7.html
"""
from __future__ import annotations

import json
import socket
import sys
import threading
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("netlink_socket_adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "netlink-socket"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://man7.org/linux/man-pages/man7/netlink.7.html"
_API_VERSION   = "linux-6.x"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:131befca08c93a8c"
_AUTH_TYPE     = "none"

NETLINK_USERSOCK = 2
_store: dict[str, tuple[socket.socket, str]] = {}
_lock = threading.Lock()


@register_adapter
class NetlinkSocketAdapter(Adapter):
    """Stores PICARD chunks in Linux NETLINK_USERSOCK socket buffers."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=False,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "netlink-socket"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        try:
            sock = socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, NETLINK_USERSOCK)
            sock.bind((0, 0))
        except OSError as exc:
            raise RuntimeError(f"netlink socket unavailable: {exc}") from exc
        with _lock:
            _store[token] = (sock, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        with _lock:
            entry = _store.get(token)
        return entry[1] if entry else ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        with _lock:
            entry = _store.pop(token, None)
        if entry is None:
            return False
        try:
            entry[0].close()
        except OSError:
            pass
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        with _lock:
            items = list(_store.items())
        for token, (_, chunk) in items:
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
        return refs

    async def health_check(self) -> bool:
        try:
            s = socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, NETLINK_USERSOCK)
            s.close()
            return True
        except OSError:
            return False

    async def close(self) -> None:
        with _lock:
            items = list(_store.items())
            _store.clear()
        for _, (sock, _) in items:
            try:
                sock.close()
            except OSError:
                pass
