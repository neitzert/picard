"""HAProxy Map adapter -- stores chunks as HAProxy runtime map entries.

Communicates with HAProxy via its Unix socket Runtime API using socat or
direct socket writes. Data is held in an in-process dict; the map entry
is the visible commitment. Linux only.

Requires: Linux, HAProxy with a stats socket
"""
from __future__ import annotations

import json
import os
import socket
import sys
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("haproxy-map adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "haproxy-map"
_API_DOCS_URL  = "https://www.haproxy.com/documentation/haproxy/management/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _send_cmd(socket_path: str, cmd: str) -> str:
    """Send a command to the HAProxy stats socket, return response."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.connect(socket_path)
        s.sendall((cmd + "\n").encode())
        chunks = []
        while True:
            data = s.recv(4096)
            if not data:
                break
            chunks.append(data)
        return b"".join(chunks).decode(errors="replace")


class HaproxyMapAdapter(Adapter):

    def __init__(
        self,
        *,
        socket_path: str = "/var/run/haproxy/admin.sock",
        map_file: str = "/etc/haproxy/picard.map",
    ) -> None:
        self._socket_path = socket_path
        self._map_file = map_file
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=4096,
            persistent=False,
            ordered=False,
            tags={"substrate": "haproxy-map", "platform": "linux"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        token = uuid.uuid4().hex
        key = f"picard-{token}"
        self._registry[token] = encoded_chunk
        if os.path.exists(self._socket_path):
            try:
                _send_cmd(self._socket_path, f"add map {self._map_file} {key} {encoded_chunk}")
            except Exception:
                pass
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token, "manifest_id": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._registry:
            return self._registry[token]
        if os.path.exists(self._socket_path):
            key = f"picard-{token}"
            result = _send_cmd(self._socket_path, f"get map {self._map_file} {key}")
            result = result.strip()
            if result and not result.startswith("Unknown"):
                return result
        raise KeyError(f"chunk not found: {token}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        existed = token in self._registry
        self._registry.pop(token, None)
        if os.path.exists(self._socket_path):
            key = f"picard-{token}"
            try:
                _send_cmd(self._socket_path, f"del map {self._map_file} {key}")
            except Exception:
                pass
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, chunk in self._registry.items():
            if _manifest_id_from_chunk(chunk) == manifest_id:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token, "manifest_id": manifest_id})))
        return refs

    async def health_check(self) -> bool:
        return os.path.exists(self._socket_path)
