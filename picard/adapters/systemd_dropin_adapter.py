"""systemd drop-in file adapter -- stores chunks in systemd unit drop-in snippets.

Each chunk is written as a drop-in .conf file under /etc/systemd/system/<unit>.d/
or ~/.config/systemd/user/<unit>.d/. The chunk is embedded as a comment in the
[Unit] section -- drop-in files must contain valid INI, so we use Description= for
small data and X-Picard-Chunk= for larger payloads.

Does NOT restart/reload units -- purely storage.

Requires: write access to drop-in directory (root for system, none for user)
"""
from __future__ import annotations

import asyncio
import json
import os
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "systemd-dropin"
_API_DOCS_URL  = "https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:dd99926804a2d030"
_AUTH_TYPE     = "none"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class SystemdDropinAdapter(Adapter):
    """Scatter chunks as systemd drop-in configuration files."""

    def __init__(
        self,
        unit_name: str = "picard-store.service",
        user_mode: bool = True,
        dropin_dir: str = "",
    ) -> None:
        self._unit = unit_name
        if dropin_dir:
            self._dir = Path(dropin_dir)
        elif user_mode:
            self._dir = Path.home() / ".config" / "systemd" / "user" / f"{unit_name}.d"
        else:
            self._dir = Path("/etc/systemd/system") / f"{unit_name}.d"
        self._dir.mkdir(parents=True, exist_ok=True)

    def _dropin_path(self, token: str) -> Path:
        return self._dir / f"picard-{token}.conf"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "filesystem", "substrate": "systemd-dropin", "platform": "linux"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        token = uuid.uuid4().hex[:12]
        path = self._dropin_path(token)
        content = (
            f"[Unit]\n"
            f"# PICARD manifest={mid}\n"
            f"X-Picard-Chunk={encoded_chunk}\n"
        )
        path.write_text(content, encoding="utf-8")
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"file": str(path), "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        text = Path(loc["file"]).read_text(encoding="utf-8")
        for line in text.splitlines():
            if line.startswith("X-Picard-Chunk="):
                return line[len("X-Picard-Chunk="):]
        raise ValueError(f"No X-Picard-Chunk in {loc['file']}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        path = Path(loc["file"])
        if not path.exists():
            return False
        path.unlink()
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for conf in self._dir.glob("picard-*.conf"):
            text = conf.read_text(encoding="utf-8")
            if f"# PICARD manifest={manifest_id}" in text:
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"file": str(conf), "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        try:
            return self._dir.is_dir()
        except Exception:
            return False
