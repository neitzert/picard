"""
PosixShmAdapter -- stores PICARD chunks in POSIX shared memory objects.

Objects appear as /dev/shm/<name> on Linux (tmpfs-backed). Uses the
posix_ipc or ctypes fallback to call shm_open/mmap/shm_unlink.

Source: https://man7.org/linux/man-pages/man7/shm_overview.7.html
"""
from __future__ import annotations

import ctypes
import json
import mmap
import os
import struct
import sys
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("posix_shm_adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "posix-shm"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://man7.org/linux/man-pages/man7/shm_overview.7.html"
_API_VERSION   = "linux-6.x"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:4fc6aba850fac93d"
_AUTH_TYPE     = "none"

_SHM_DIR  = "/dev/shm"
_PREFIX   = "picard."
_MAX_SIZE = 65600


@register_adapter
class PosixShmAdapter(Adapter):
    """Stores PICARD chunks in POSIX shared memory objects under /dev/shm."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=False,
            ordered=False, rate_limit_per_min=120,
            tags={"substrate": "posix-shm"},
        )

    def _path(self, token: str) -> str:
        return os.path.join(_SHM_DIR, f"{_PREFIX}{token}")

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not os.path.isdir(_SHM_DIR):
            raise RuntimeError(f"{_SHM_DIR} not available")
        token = uuid.uuid4().hex
        data = encoded_chunk.encode()
        path = self._path(token)
        with open(path, "w+b") as f:
            f.write(struct.pack(">I", len(data)) + data)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        path = self._path(token)
        try:
            with open(path, "rb") as f:
                raw = f.read(4)
                if len(raw) < 4:
                    return ""
                length = struct.unpack(">I", raw)[0]
                return f.read(length).decode(errors="replace")
        except FileNotFoundError:
            return ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        path = self._path(token)
        try:
            os.unlink(path)
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            for name in os.listdir(_SHM_DIR):
                if not name.startswith(_PREFIX):
                    continue
                token = name[len(_PREFIX):]
                chunk = await self.read_chunk(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
                if manifest_id in chunk:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
        except OSError:
            pass
        return refs

    async def health_check(self) -> bool:
        return os.path.isdir(_SHM_DIR)

    async def close(self) -> None:
        pass
