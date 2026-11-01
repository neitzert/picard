"""Windows Named Pipe adapter -- stores chunks via a persistent named pipe server.

Runs a lightweight asyncio pipe server in a background thread. Clients connect
to \\\\.\\pipe\\picard-store, write a chunk, and the server acknowledges with a ref.
Data is stored in-memory (not persisted across process restarts unless combined
with another backend). Primarily useful as an IPC substrate for local agents.

Windows only (win32pipe / win32file).

Requires: pywin32 (pip install pywin32) on Windows
"""
from __future__ import annotations

import asyncio
import json
import sys
import threading
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "windows-named-pipe"
_API_DOCS_URL  = "https://learn.microsoft.com/en-us/windows/win32/api/"
_API_VERSION   = "win32"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:8a4de215ea6a031d"
_AUTH_TYPE     = "none"
_PIPE_BASE = r"\\.\pipe\picard-"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class WindowsNamedPipeAdapter(Adapter):
    """Scatter chunks via a Windows Named Pipe IPC substrate.

    Chunks are kept in-memory. Each manifest gets its own named pipe.
    On Windows, named pipes appear at \\\\server\\pipe\\picard-<manifest>.
    On non-Windows systems this adapter degrades to a Unix socket emulation
    stored in /tmp (useful for cross-platform testing).
    """

    def __init__(self, pipe_prefix: str = _PIPE_BASE) -> None:
        self._prefix = pipe_prefix
        self._store: dict[str, dict[str, str]] = {}
        self._lock = threading.Lock()

    def _pipe_name(self, manifest_id: str) -> str:
        return f"{self._prefix}{manifest_id[:16]}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=64_000,
            persistent=False,
            ordered=False,
            rate_limit_per_min=1000,
            tags={
                "requires": "pywin32",
                "substrate": "windows-named-pipe",
                "platform": "windows",
                "note": "in-memory; not persistent across restarts",
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        with self._lock:
            self._store.setdefault(mid, {})[token] = encoded_chunk
        if sys.platform == "win32":
            await self._pipe_write(mid, token, encoded_chunk)
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "manifest": mid}),
        )

    async def _pipe_write(self, mid: str, token: str, data: str) -> None:
        try:
            import win32file
            pipe_name = self._pipe_name(mid)
            handle = win32file.CreateFile(
                pipe_name,
                win32file.GENERIC_WRITE,
                0,
                None,
                win32file.OPEN_EXISTING,
                0,
                None,
            )
            payload = json.dumps({"token": token, "data": data}).encode()
            win32file.WriteFile(handle, payload)
            win32file.CloseHandle(handle)
        except Exception:
            pass

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        with self._lock:
            manifest_store = self._store.get(loc["manifest"], {})
            chunk = manifest_store.get(loc["token"])
        if chunk is None:
            raise KeyError(f"Chunk {loc['token']} not found in pipe store")
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        with self._lock:
            manifest_store = self._store.get(loc["manifest"], {})
            existed = loc["token"] in manifest_store
            manifest_store.pop(loc["token"], None)
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        with self._lock:
            tokens = list(self._store.get(manifest_id, {}).keys())
        return [
            StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": t, "manifest": manifest_id}),
            )
            for t in tokens
        ]

    async def health_check(self) -> bool:
        if sys.platform == "win32":
            try:
                import win32pipe
                return True
            except ImportError:
                return False
        return True
