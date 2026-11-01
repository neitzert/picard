"""Helm chart OCI adapter -- stores chunks in Chart.yaml description fields.

Pushes minimal charts to an OCI registry via helm CLI subprocess.
Requires: helm CLI, OCI registry credentials.
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import tempfile
import textwrap
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "helm-chart"
_API_DOCS_URL  = "https://helm.sh/docs/"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _manifest_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class HelmChartAdapter(Adapter):

    def __init__(
        self,
        *,
        oci_registry: str = "",
        chart_name_prefix: str = "picard-chunk",
        username: str = "",
        password: str = "",
    ) -> None:
        self._registry = oci_registry.rstrip("/")
        self._prefix = chart_name_prefix
        self._username = username
        self._password = password
        self._logged_in = False
        self._reg: dict[str, str] = {}

    async def _ensure_login(self) -> None:
        if self._logged_in or not self._username:
            return
        host = self._registry.removeprefix("oci://").split("/")[0]
        proc = await asyncio.create_subprocess_exec(
            "helm", "registry", "login", host,
            "--username", self._username, "--password-stdin",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await proc.communicate(input=self._password.encode())
        self._logged_in = True

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=512,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"substrate": "helm-chart-description", "requires": "helm-cli,oci-registry"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        await self._ensure_login()
        token = uuid.uuid4().hex[:12]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        chart_name = f"{self._prefix}-{token}"
        version = "0.1.0"

        with tempfile.TemporaryDirectory() as tmpdir:
            chart_dir = os.path.join(tmpdir, chart_name)
            os.makedirs(chart_dir)
            chart_yaml = textwrap.dedent(f"""\
                apiVersion: v2
                name: {chart_name}
                version: {version}
                description: {encoded_chunk}
                appVersion: "1.0"
                annotations:
                  picard/manifest: "{manifest_id}"
            """)
            with open(os.path.join(chart_dir, "Chart.yaml"), "w") as f:
                f.write(chart_yaml)
            pkg_proc = await asyncio.create_subprocess_exec(
                "helm", "package", chart_dir, "--destination", tmpdir,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await pkg_proc.communicate()
            if pkg_proc.returncode != 0:
                raise RuntimeError(f"helm package failed: {stderr.decode()}")
            tgz = os.path.join(tmpdir, f"{chart_name}-{version}.tgz")
            push_proc = await asyncio.create_subprocess_exec(
                "helm", "push", tgz, self._registry,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            _, push_err = await push_proc.communicate()
            if push_proc.returncode != 0:
                raise RuntimeError(f"helm push failed: {push_err.decode()}")

        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({
                "token": token, "chart": chart_name,
                "version": version, "manifest": manifest_id,
            }),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        await self._ensure_login()
        chart_ref = f"{self._registry}/{loc['chart']}:{loc['version']}"
        with tempfile.TemporaryDirectory() as tmpdir:
            proc = await asyncio.create_subprocess_exec(
                "helm", "pull", chart_ref, "--destination", tmpdir, "--untar",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()
            chart_yaml = os.path.join(tmpdir, loc["chart"], "Chart.yaml")
            if not os.path.exists(chart_yaml):
                raise KeyError(f"helm-chart chunk not found: {token}")
            with open(chart_yaml) as f:
                content = f.read()
        import re
        m = re.search(r"^description:\s*(.+)$", content, re.MULTILINE)
        if not m:
            raise KeyError(f"helm-chart description missing: {token}")
        chunk = m.group(1).strip()
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        return shutil.which("helm") is not None

    async def close(self) -> None:
        self._reg.clear()
