"""
PrctlNameAdapter -- stores PICARD chunks using Linux thread names as visible commitments.

Each chunk spawns one daemon thread. The thread's name (15 bytes, visible in
/proc/<pid>/task/<tid>/comm and ps/top) is set to `picard.<token[:13]>` via
prctl(PR_SET_NAME). The full chunk lives in-process; the thread name is the
commitment showing data is being held.

Source: https://man7.org/linux/man-pages/man2/prctl.2.html
"""
from __future__ import annotations

import ctypes
import json
import sys
import threading
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("prctl_name_adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "prctl-name"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://man7.org/linux/man-pages/man2/prctl.2.html"
_API_VERSION   = "linux-6.x"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:5024380b1152b90d"
_AUTH_TYPE     = "none"

_PR_SET_NAME = 15

try:
    _libc = ctypes.CDLL("libc.so.6", use_errno=True)
    _prctl = _libc.prctl
    _prctl.restype = ctypes.c_int
    _PRCTL_OK = True
except Exception:
    _PRCTL_OK = False

_store: dict[str, tuple[threading.Event, str]] = {}
_lock = threading.Lock()


def _thread_body(token: str, stop: threading.Event) -> None:
    if _PRCTL_OK:
        name = f"picard.{token[:13]}".encode()[:15]
        _prctl(_PR_SET_NAME, name, 0, 0, 0)
    stop.wait()


@register_adapter
class PrctlNameAdapter(Adapter):
    """Stores PICARD chunks using Linux thread names as visible commitments."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=False,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "prctl-thread-name"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        stop = threading.Event()
        t = threading.Thread(target=_thread_body, args=(token, stop), daemon=True)
        t.start()
        with _lock:
            _store[token] = (stop, encoded_chunk)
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
        entry[0].set()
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
            if not _PRCTL_OK:
                return False
            ret = _prctl(_PR_SET_NAME, threading.current_thread().name.encode()[:15], 0, 0, 0)
            return ret == 0
        except Exception:
            return False

    async def close(self) -> None:
        with _lock:
            items = list(_store.items())
            _store.clear()
        for _, (stop, _) in items:
            stop.set()
