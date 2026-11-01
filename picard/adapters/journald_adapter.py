"""
JournaldAdapter -- stores PICARD chunks as structured systemd journal entries.

Data encoded as PICARD_CHUNK structured fields alongside PICARD_TOKEN and
PICARD_MANIFEST fields. Individual deletion is not supported natively; delete_chunk
logs a tombstone entry and removes from in-process index.

Source: https://www.freedesktop.org/software/systemd/man/sd_journal_send.html
"""
from __future__ import annotations

import asyncio
import ctypes
import json
import sys
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("journald_adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "journald"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://www.freedesktop.org/software/systemd/man/sd_journal_send.html"
_API_VERSION   = "systemd-250+"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:31b6fe22a209c644"
_AUTH_TYPE     = "none"

try:
    _libsd = ctypes.CDLL("libsystemd.so.0", use_errno=True)
    _sd_journal_send = _libsd.sd_journal_send
    _sd_journal_send.restype = ctypes.c_int
    _SYSTEMD_OK = True
except Exception:
    _SYSTEMD_OK = False

_store: dict[str, str] = {}
_deleted: set[str] = set()


def _send_journal(fields: dict[str, str]) -> None:
    if not _SYSTEMD_OK:
        return
    args = [f"{k}={v}".encode() for k, v in fields.items()]
    c_args = [ctypes.c_char_p(a) for a in args]
    c_args.append(ctypes.c_char_p(None))
    _sd_journal_send(*c_args)


@register_adapter
class JournaldAdapter(Adapter):
    """Stores PICARD chunks in the systemd journal as structured log entries."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "systemd-journal"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        manifest_prefix = encoded_chunk[:32]
        _send_journal({
            "MESSAGE":          "picard chunk stored",
            "PICARD_TOKEN":     token,
            "PICARD_MANIFEST":  manifest_prefix,
            "PICARD_CHUNK":     encoded_chunk,
        })
        _store[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        if token in _store:
            return _store[token]
        try:
            proc = await asyncio.create_subprocess_exec(
                "journalctl", "--output=json", f"PICARD_TOKEN={token}",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            out, _ = await asyncio.wait_for(proc.communicate(), timeout=5)
            for line in out.decode(errors="replace").splitlines():
                try:
                    entry = json.loads(line)
                    chunk = entry.get("PICARD_CHUNK", "")
                    if chunk and token not in _deleted:
                        return chunk
                except Exception:
                    pass
        except Exception:
            pass
        return ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        _store.pop(token, None)
        _deleted.add(token)
        _send_journal({"MESSAGE": "picard chunk deleted", "PICARD_TOKEN": token, "PICARD_DELETED": "1"})
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, chunk in list(_store.items()):
            if token not in _deleted and manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
        if not refs:
            try:
                proc = await asyncio.create_subprocess_exec(
                    "journalctl", "--output=json", f"PICARD_MANIFEST={manifest_id[:32]}",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                out, _ = await asyncio.wait_for(proc.communicate(), timeout=5)
                for line in out.decode(errors="replace").splitlines():
                    try:
                        entry = json.loads(line)
                        tok = entry.get("PICARD_TOKEN", "")
                        if tok and tok not in _deleted and manifest_id in entry.get("PICARD_CHUNK", ""):
                            refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": tok})))
                    except Exception:
                        pass
            except Exception:
                pass
        return refs

    async def health_check(self) -> bool:
        return _SYSTEMD_OK

    async def close(self) -> None:
        pass
