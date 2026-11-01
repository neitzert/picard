"""Snap configuration adapter -- stores chunks as snap app configuration values.

Snap apps have a key/value configuration store accessible via 'snapctl' (inside
snaps) or 'snap set/get <snapname> key=value' (outside).
This adapter uses the external 'snap set/get' CLI.

Each chunk is stored as a dotted-path key under a picard.manifest namespace.

Requires: snap CLI (snapd installed), and a snap app name to target
"""
from __future__ import annotations

import asyncio
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "snap-config"
_API_DOCS_URL  = "https://snapcraft.io/docs"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:808ff117ed1b4a29"
_AUTH_TYPE     = "none"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class SnapConfigAdapter(Adapter):
    """Scatter chunks as snap app configuration key/value entries."""

    def __init__(self, snap_name: str = "picard") -> None:
        self._snap = snap_name

    async def _run(self, *args: str) -> str:
        proc = await asyncio.create_subprocess_exec(
            "snap", *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"snap {args[0]} failed: {err.decode()}")
        return out.decode().strip()

    def _key(self, mid: str, token: str) -> str:
        return f"picard.{mid[:8]}.{token}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=4_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "snapd", "substrate": "snap-config", "platform": "linux"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        token = uuid.uuid4().hex[:8]
        key = self._key(mid, token)
        await self._run("set", self._snap, f"{key}={encoded_chunk}")
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"key": key, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        out = await self._run("get", self._snap, loc["key"])
        return out

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            await self._run("unset", self._snap, loc["key"])
            return True
        except RuntimeError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"picard.{manifest_id[:8]}."
        try:
            out = await self._run("get", "-d", self._snap, f"picard.{manifest_id[:8]}")
            data = json.loads(out)
        except (RuntimeError, json.JSONDecodeError):
            return []
        refs = []

        def _walk(obj: dict, path: str = "") -> None:
            for k, v in obj.items():
                full_key = f"{path}.{k}" if path else k
                if isinstance(v, dict):
                    _walk(v, full_key)
                elif isinstance(v, str):
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"key": full_key, "manifest": manifest_id}),
                    ))

        _walk(data)
        return refs

    async def health_check(self) -> bool:
        try:
            proc = await asyncio.create_subprocess_exec(
                "snap", "version",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()
            return proc.returncode == 0
        except Exception:
            return False
