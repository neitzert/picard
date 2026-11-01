"""NTFS Alternate Data Stream (ADS) adapter -- stores chunks as file alternate streams.

NTFS supports multiple named data streams on a single file (file:streamname).
Each chunk is stored as a separate ADS on a base file. Reads/writes the raw
stream bytes using Python's built-in open() on Windows, or the 'setfattr' approach
on Linux with NTFS-3g mounts.

Windows only for native operation. Falls back to file:stream emulation on Linux.

Requires: Windows NTFS filesystem or NTFS-3g on Linux
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "ntfs-ads"
_API_DOCS_URL  = "https://learn.microsoft.com/en-us/windows/win32/fileio/file-streams"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:ae75d8788c072462"
_AUTH_TYPE     = "none"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class NtfsAdsAdapter(Adapter):
    """Scatter chunks as NTFS Alternate Data Streams on a base file."""

    def __init__(
        self,
        base_file: str = "",
        storage_dir: str = "",
    ) -> None:
        if base_file:
            self._base = Path(base_file)
        else:
            d = Path(storage_dir or os.environ.get("ADS_STORE_DIR", ".picard-ads"))
            d.mkdir(parents=True, exist_ok=True)
            self._base = d / "picard.store"
        if not self._base.exists():
            self._base.touch()

    def _stream_name(self, mid: str, token: str) -> str:
        return f"picard.{mid[:8]}.{token}"

    def _stream_path(self, mid: str, token: str) -> str:
        return f"{self._base}:{self._stream_name(mid, token)}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=100,
            tags={
                "requires": "ntfs-filesystem",
                "substrate": "ntfs-alternate-data-streams",
                "platform": "windows",
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        token = uuid.uuid4().hex[:12]
        stream_path = self._stream_path(mid, token)
        with open(stream_path, "w", encoding="utf-8") as f:
            f.write(encoded_chunk)
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"stream": self._stream_name(mid, token), "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        stream_path = f"{self._base}:{loc['stream']}"
        with open(stream_path, "r", encoding="utf-8") as f:
            return f.read()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if sys.platform != "win32":
            return False
        loc = json.loads(ref.location)
        stream_path = f"{self._base}:{loc['stream']}"
        try:
            os.remove(stream_path)
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"picard.{manifest_id[:8]}."
        if sys.platform != "win32":
            return []
        try:
            import subprocess
            result = subprocess.run(
                ["cmd", "/c", f"dir /r \"{self._base}\""],
                capture_output=True, text=True,
            )
            refs = []
            for line in result.stdout.splitlines():
                if ":" in line and prefix in line:
                    parts = line.strip().split(":")
                    for p in parts:
                        p = p.strip()
                        if p.startswith(prefix):
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"stream": p, "manifest": manifest_id}),
                            ))
            return refs
        except Exception:
            return []

    async def health_check(self) -> bool:
        if sys.platform != "win32":
            return False
        try:
            test_stream = f"{self._base}:picard.health"
            with open(test_stream, "w") as f:
                f.write("ok")
            with open(test_stream, "r") as f:
                val = f.read()
            os.remove(test_stream)
            return val == "ok"
        except Exception:
            return False
