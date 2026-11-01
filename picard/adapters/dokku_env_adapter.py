"""Dokku environment variable adapter -- stores chunks via dokku config:set over SSH.

Dokku apps store configuration as environment variables (Heroku-style).
This adapter uses SSH to invoke 'dokku config:set' and 'dokku config:get'.

Requires: asyncssh or system ssh in PATH
Env: DOKKU_HOST, DOKKU_SSH_KEY (path to private key)
"""
from __future__ import annotations

import asyncio
import json
import os
import shlex
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "dokku-env"
_API_DOCS_URL  = "https://dokku.com/docs/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:89e3de3b02b54776"
_AUTH_TYPE     = "none"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class DokkuEnvAdapter(Adapter):
    """Scatter chunks as Dokku application config environment variables via SSH."""

    def __init__(
        self,
        host: str = "",
        app: str = "",
        ssh_key: str = "",
        ssh_user: str = "dokku",
        ssh_port: int = 22,
    ) -> None:
        self._host = host or os.environ.get("DOKKU_HOST", "")
        self._app = app
        self._key = ssh_key or os.environ.get("DOKKU_SSH_KEY", "")
        self._user = ssh_user
        self._port = ssh_port

    async def _run(self, *cmd: str) -> str:
        ssh_cmd = ["ssh", "-o", "StrictHostKeyChecking=accept-new"]
        if self._key:
            ssh_cmd += ["-i", self._key]
        if self._port != 22:
            ssh_cmd += ["-p", str(self._port)]
        ssh_cmd += [f"{self._user}@{self._host}"] + list(cmd)
        proc = await asyncio.create_subprocess_exec(
            *ssh_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await proc.communicate()
        if proc.returncode not in (0, 1):
            raise RuntimeError(f"dokku ssh failed: {err.decode()}")
        return out.decode()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "ssh", "substrate": "dokku-config-env"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        key = f"PICARD_{mid[:8]}_{uuid.uuid4().hex[:8]}"
        await self._run("config:set", "--no-restart", self._app, f"{key}={encoded_chunk}")
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"key": key, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        out = await self._run("config:get", self._app, loc["key"])
        value = out.strip()
        if not value:
            raise KeyError(f"Config key {loc['key']} not found or empty")
        return value

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            await self._run("config:unset", "--no-restart", self._app, loc["key"])
            return True
        except RuntimeError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"PICARD_{manifest_id[:8]}_"
        try:
            out = await self._run("config", "--no-color", self._app)
        except RuntimeError:
            return []
        refs = []
        for line in out.splitlines():
            if ":" in line:
                key = line.split(":")[0].strip()
                if key.startswith(prefix):
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"key": key, "manifest": manifest_id}),
                    ))
        return refs

    async def health_check(self) -> bool:
        if not self._host or not self._app:
            return False
        try:
            out = await self._run("version")
            return "dokku" in out.lower()
        except Exception:
            return False
