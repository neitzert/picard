"""
SysvIpcAdapter -- stores PICARD chunks in SysV shared memory segments.

Each chunk is stored in a kernel-allocated shared memory segment identified by
a numeric SHMID visible in `ipcs -m`. Data persists until shmctl(IPC_RMID) or
reboot. Uses ctypes to call shmget/shmat/shmdt/shmctl.

Source: https://man7.org/linux/man-pages/man2/shmget.2.html
"""
from __future__ import annotations

import ctypes
import json
import struct
import sys
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("sysv_ipc_adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "sysv-ipc"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://man7.org/linux/man-pages/man2/shmget.2.html"
_API_VERSION   = "linux-6.x"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:e7d4d043bdef09a4"
_AUTH_TYPE     = "none"

_IPC_PRIVATE = 0
_IPC_CREAT   = 0o1000
_IPC_RMID    = 0
_SHM_RDONLY  = 0o10000

try:
    _libc = ctypes.CDLL("libc.so.6", use_errno=True)
    _shmget = _libc.shmget
    _shmat  = _libc.shmat
    _shmdt  = _libc.shmdt
    _shmctl = _libc.shmctl
    _shmget.restype = ctypes.c_int
    _shmat.restype  = ctypes.c_void_p
    _shmdt.restype  = ctypes.c_int
    _shmctl.restype = ctypes.c_int
    _LIBC_OK = True
except Exception:
    _LIBC_OK = False

_store: dict[str, tuple[int, str]] = {}  # token -> (shmid, chunk)


@register_adapter
class SysvIpcAdapter(Adapter):
    """Stores PICARD chunks in SysV shared memory segments."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "sysv-shm"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not _LIBC_OK:
            raise RuntimeError("libc.so.6 not available")
        token = uuid.uuid4().hex
        data = encoded_chunk.encode()
        size = 4 + len(data)
        shmid = _shmget(_IPC_PRIVATE, size, _IPC_CREAT | 0o666)
        if shmid < 0:
            raise OSError(ctypes.get_errno(), "shmget failed")
        ptr = _shmat(shmid, None, 0)
        if ptr is None or ptr == ctypes.c_void_p(-1).value:
            _shmctl(shmid, _IPC_RMID, None)
            raise OSError(ctypes.get_errno(), "shmat failed")
        ctypes.memmove(ptr, struct.pack(">I", len(data)) + data, size)
        _shmdt(ptr)
        _store[token] = (shmid, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token, "shmid": shmid}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if not _LIBC_OK:
            return ""
        loc = json.loads(ref.location)
        token = loc["token"]
        shmid = loc.get("shmid", _store.get(token, (None,))[0])
        if shmid is None:
            return _store.get(token, ("", ""))[1]
        ptr = _shmat(shmid, None, _SHM_RDONLY)
        if ptr is None or ptr == ctypes.c_void_p(-1).value:
            return _store.get(token, ("", ""))[1]
        length = struct.unpack(">I", ctypes.string_at(ptr, 4))[0]
        data = ctypes.string_at(ptr + 4, length)
        _shmdt(ptr)
        return data.decode(errors="replace")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if not _LIBC_OK:
            return False
        loc = json.loads(ref.location)
        token = loc["token"]
        shmid = loc.get("shmid")
        _store.pop(token, None)
        if shmid is None:
            return False
        return _shmctl(shmid, _IPC_RMID, None) == 0

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, (shmid, chunk) in list(_store.items()):
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token, "shmid": shmid})))
        return refs

    async def health_check(self) -> bool:
        if not _LIBC_OK:
            return False
        try:
            shmid = _shmget(_IPC_PRIVATE, 1, _IPC_CREAT | 0o666)
            if shmid < 0:
                return False
            _shmctl(shmid, _IPC_RMID, None)
            return True
        except Exception:
            return False

    async def close(self) -> None:
        pass
