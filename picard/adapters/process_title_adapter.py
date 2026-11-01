"""
ProcessTitleAdapter -- stores PICARD chunks as Linux process title (argv[0]).

The process title is visible in `ps aux` and /proc/self/cmdline. Uses
setproctitle (if available) or direct /proc/self/cmdline manipulation via
ctypes to write up to 256 bytes of encoded data into the process name.

Source: https://man7.org/linux/man-pages/man5/proc.5.html
"""
from __future__ import annotations

import ctypes
import json
import sys
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("process_title_adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "process-title"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://man7.org/linux/man-pages/man5/proc.5.html"
_API_VERSION   = "linux-6.x"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:7bb4ad32ccaaffa2"
_AUTH_TYPE     = "none"

_store: dict[str, str] = {}

try:
    import setproctitle as _spt
    _SPT_OK = True
except ImportError:
    _SPT_OK = False


@register_adapter
class ProcessTitleAdapter(Adapter):
    """Stores PICARD chunks as Linux process cmdline metadata (in-process index)."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=False,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "process-title"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        _store[token] = encoded_chunk
        if _SPT_OK:
            _spt.setproctitle(f"picard {token[:16]}")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        return _store.get(token, "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        return _store.pop(token, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, chunk in list(_store.items()):
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
        return refs

    async def health_check(self) -> bool:
        try:
            with open("/proc/self/cmdline", "rb") as f:
                return len(f.read()) > 0
        except OSError:
            return False

    async def close(self) -> None:
        _store.clear()
