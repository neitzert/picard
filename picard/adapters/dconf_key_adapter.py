"""dconf key adapter -- stores chunks as dconf/GSettings string values (Linux GNOME).

dconf is the low-level configuration database used by GNOME and GTK apps.
Arbitrary keys can be written to custom schemas or under /org/gnome/desktop/
if a writable path exists. Uses 'dconf' CLI.

Only works on Linux with dconf installed and a running D-Bus session.

Requires: dconf CLI (part of libdconf on most Linux distros)
"""
from __future__ import annotations

import asyncio
import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "dconf-key"
_BASE_PATH     = "/org/picard/"
_API_DOCS_URL  = "https://wiki.gnome.org/Projects/dconf"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:f2b7067043c2811b"
_AUTH_TYPE     = "none"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class DconfKeyAdapter(Adapter):
    """Scatter chunks as dconf key/value entries under /org/picard/."""

    def __init__(self, base_path: str = _BASE_PATH) -> None:
        self._base = base_path.rstrip("/") + "/"

    async def _run(self, *args: str) -> str:
        proc = await asyncio.create_subprocess_exec(
            "dconf", *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"dconf {args[0]} failed: {err.decode()}")
        return out.decode().strip()

    def _key_path(self, mid: str, token: str) -> str:
        return f"{self._base}{mid[:8]}/{token}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "dconf", "substrate": "dconf-gnome", "platform": "linux"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        token = uuid.uuid4().hex[:12]
        path = self._key_path(mid, token)
        escaped = encoded_chunk.replace("'", "\\'")
        await self._run("write", path, f"'{escaped}'")
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"path": path, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        raw = await self._run("read", loc["path"])
        if raw.startswith("'") and raw.endswith("'"):
            return raw[1:-1].replace("\\'", "'")
        return raw

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            await self._run("reset", loc["path"])
            return True
        except RuntimeError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        dir_path = f"{self._base}{manifest_id[:8]}/"
        try:
            out = await self._run("list", dir_path)
        except RuntimeError:
            return []
        refs = []
        for key in out.splitlines():
            key = key.strip()
            if key:
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"path": dir_path + key, "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        try:
            await self._run("list", "/")
            return True
        except Exception:
            return False
