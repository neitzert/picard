"""macOS defaults (plist) adapter -- stores chunks as NSUserDefaults entries.

Uses the 'defaults' CLI to read/write preference keys under a custom domain.
Works on macOS only. Chunks are stored as string values.

Requires: macOS (defaults CLI in /usr/bin/defaults)
"""
from __future__ import annotations

import asyncio
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "macos-defaults"
_DOMAIN        = "io.picard.store"
_API_DOCS_URL  = "https://developer.apple.com/documentation/foundation/userdefaults"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:41af28798e914e4b"
_AUTH_TYPE     = "none"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class MacOSDefaultsAdapter(Adapter):
    """Scatter chunks as macOS NSUserDefaults preference entries."""

    def __init__(self, domain: str = _DOMAIN) -> None:
        self._domain = domain

    async def _run(self, *args: str) -> str:
        proc = await asyncio.create_subprocess_exec(
            "defaults", *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await proc.communicate()
        if proc.returncode not in (0,):
            raise RuntimeError(f"defaults {args[0]} failed: {err.decode()}")
        return out.decode().strip()

    def _pref_key(self, mid: str, token: str) -> str:
        return f"picard.{mid[:8]}.{token}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=1_000_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "defaults-cli", "substrate": "macos-nsuserdefaults", "platform": "macos"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        token = uuid.uuid4().hex[:12]
        key = self._pref_key(mid, token)
        await self._run("write", self._domain, key, "-string", encoded_chunk)
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"key": key, "manifest": mid, "domain": self._domain}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        return await self._run("read", loc["domain"], loc["key"])

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            await self._run("delete", loc["domain"], loc["key"])
            return True
        except RuntimeError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"picard.{manifest_id[:8]}."
        try:
            out = await self._run("read", self._domain)
        except RuntimeError:
            return []
        refs = []
        current_key: str | None = None
        for line in out.splitlines():
            line = line.strip()
            if " = " in line and not line.startswith('"'):
                key_part = line.split(" = ")[0].strip().strip('"')
                if key_part.startswith(prefix):
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({
                            "key": key_part,
                            "manifest": manifest_id,
                            "domain": self._domain,
                        }),
                    ))
        return refs

    async def health_check(self) -> bool:
        try:
            proc = await asyncio.create_subprocess_exec(
                "defaults", "help",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()
            return True
        except Exception:
            return False
