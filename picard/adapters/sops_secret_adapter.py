"""SOPS (Secrets OPerationS) file adapter -- stores chunks as entries in a SOPS-encrypted file.

Each manifest gets its own SOPS YAML file. Chunks are stored as YAML keys.
Encryption/decryption is handled by the sops binary (must be in PATH).

Requires: sops CLI in PATH, age or GPG key configured
"""
from __future__ import annotations

import asyncio
import json
import os
import uuid
from pathlib import Path
from typing import Sequence

import yaml

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "sops-secret"
_API_DOCS_URL  = "https://getsops.io/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class SopsSecretAdapter(Adapter):
    """Scatter chunks as entries in SOPS-encrypted YAML files.

    Each manifest ID maps to one SOPS-encrypted YAML file.
    Chunks are keyed by a random token under a 'picard' top-level key.
    """

    def __init__(
        self,
        storage_dir: str = "",
        age_recipients: str = "",
        sops_config: str = "",
    ) -> None:
        self._dir = Path(storage_dir or os.environ.get("SOPS_STORE_DIR", ".picard-sops"))
        self._recipients = age_recipients or os.environ.get("SOPS_AGE_RECIPIENTS", "")
        self._config = sops_config
        self._dir.mkdir(parents=True, exist_ok=True)

    def _sops_file(self, manifest_id: str) -> Path:
        safe = manifest_id.replace("/", "_").replace(":", "_")[:32]
        return self._dir / f"{safe}.sops.yaml"

    async def _sops_decrypt(self, path: Path) -> dict:
        cmd = ["sops", "--decrypt", "--output-type", "yaml", str(path)]
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        out, err = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"sops decrypt failed: {err.decode()}")
        return yaml.safe_load(out.decode()) or {}

    async def _sops_encrypt_write(self, path: Path, data: dict) -> None:
        import tempfile
        plain = yaml.dump(data, default_flow_style=False)
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, dir=self._dir
        ) as f:
            f.write(plain)
            tmp = f.name
        try:
            cmd = ["sops", "--encrypt"]
            if self._recipients:
                cmd += ["--age", self._recipients]
            if self._config:
                cmd += ["--config", self._config]
            cmd += ["--in-place", tmp]
            proc = await asyncio.create_subprocess_exec(
                *cmd, stderr=asyncio.subprocess.PIPE
            )
            _, err = await proc.communicate()
            if proc.returncode != 0:
                raise RuntimeError(f"sops encrypt failed: {err.decode()}")
            os.replace(tmp, path)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=1_000_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "sops,pyyaml", "substrate": "sops-encrypted-yaml"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        path = self._sops_file(mid)
        if path.exists():
            data = await self._sops_decrypt(path)
        else:
            data = {}
        data.setdefault("picard", {})[token] = encoded_chunk
        await self._sops_encrypt_write(path, data)
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "manifest": mid, "file": str(path)}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        path = Path(loc["file"])
        data = await self._sops_decrypt(path)
        chunk = data.get("picard", {}).get(loc["token"])
        if chunk is None:
            raise KeyError(f"Token {loc['token']} not in {path}")
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        path = Path(loc["file"])
        if not path.exists():
            return False
        data = await self._sops_decrypt(path)
        picard = data.get("picard", {})
        if loc["token"] not in picard:
            return False
        del picard[loc["token"]]
        if picard:
            data["picard"] = picard
            await self._sops_encrypt_write(path, data)
        else:
            path.unlink(missing_ok=True)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        path = self._sops_file(manifest_id)
        if not path.exists():
            return []
        data = await self._sops_decrypt(path)
        refs = []
        for token in data.get("picard", {}):
            refs.append(StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": token, "manifest": manifest_id, "file": str(path)}),
            ))
        return refs

    async def health_check(self) -> bool:
        try:
            proc = await asyncio.create_subprocess_exec(
                "sops", "--version",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            await proc.communicate()
            return proc.returncode == 0
        except Exception:
            return False
