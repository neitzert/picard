"""Ansible Vault variable file adapter -- stores chunks as vault-encrypted YAML vars.

Each manifest maps to one Ansible Vault-encrypted YAML file.
Chunks are stored under random keys in the 'picard_chunks' dict.
Requires the ansible-vault CLI or ansible package.

Requires: ansible (for ansible-vault CLI) or ansible-vault Python package
Env: ANSIBLE_VAULT_PASSWORD or ANSIBLE_VAULT_PASSWORD_FILE
"""
from __future__ import annotations

import asyncio
import json
import os
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "ansible-vault-var"
_API_DOCS_URL  = "https://docs.ansible.com/ansible/latest/vault_guide/index.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:484870a7ab1c535b"
_AUTH_TYPE     = "none"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class AnsibleVaultVarAdapter(Adapter):
    """Scatter chunks as entries in Ansible Vault-encrypted variable files."""

    def __init__(
        self,
        storage_dir: str = "",
        password: str = "",
        password_file: str = "",
    ) -> None:
        self._dir = Path(storage_dir or os.environ.get("ANSIBLE_VAULT_STORE_DIR", ".picard-vault"))
        self._password = password or os.environ.get("ANSIBLE_VAULT_PASSWORD", "")
        self._password_file = password_file or os.environ.get("ANSIBLE_VAULT_PASSWORD_FILE", "")
        self._dir.mkdir(parents=True, exist_ok=True)
        self._pw_file: Path | None = None

    def _vault_file(self, manifest_id: str) -> Path:
        safe = manifest_id.replace("/", "_").replace(":", "_")[:32]
        return self._dir / f"{safe}.vault.yaml"

    async def _ensure_pw_file(self) -> str:
        if self._password_file:
            return self._password_file
        if self._pw_file and self._pw_file.exists():
            return str(self._pw_file)
        if self._password:
            tmp = self._dir / ".vault_pw"
            tmp.write_text(self._password)
            tmp.chmod(0o600)
            self._pw_file = tmp
            return str(tmp)
        raise RuntimeError("No Ansible Vault password configured")

    async def _run_vault(self, *args: str) -> bytes:
        pw_file = await self._ensure_pw_file()
        cmd = ["ansible-vault"] + list(args) + [f"--vault-password-file={pw_file}"]
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        out, err = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"ansible-vault failed: {err.decode()}")
        return out

    async def _decrypt_file(self, path: Path) -> dict:
        import yaml
        out = await self._run_vault("decrypt", "--output=-", str(path))
        return yaml.safe_load(out.decode()) or {}

    async def _encrypt_write(self, path: Path, data: dict) -> None:
        import tempfile
        import yaml
        plain = yaml.dump(data, default_flow_style=False)
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, dir=self._dir
        ) as f:
            f.write(plain)
            tmp = f.name
        try:
            await self._run_vault("encrypt", tmp)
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
            tags={"requires": "ansible-vault,pyyaml", "substrate": "ansible-vault-yaml"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        path = self._vault_file(mid)
        if path.exists():
            data = await self._decrypt_file(path)
        else:
            data = {}
        data.setdefault("picard_chunks", {})[token] = encoded_chunk
        await self._encrypt_write(path, data)
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "manifest": mid, "file": str(path)}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        data = await self._decrypt_file(Path(loc["file"]))
        chunk = data.get("picard_chunks", {}).get(loc["token"])
        if chunk is None:
            raise KeyError(f"Token {loc['token']} not found")
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        path = Path(loc["file"])
        if not path.exists():
            return False
        data = await self._decrypt_file(path)
        chunks = data.get("picard_chunks", {})
        if loc["token"] not in chunks:
            return False
        del chunks[loc["token"]]
        if chunks:
            data["picard_chunks"] = chunks
            await self._encrypt_write(path, data)
        else:
            path.unlink(missing_ok=True)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        path = self._vault_file(manifest_id)
        if not path.exists():
            return []
        data = await self._decrypt_file(path)
        refs = []
        for token in data.get("picard_chunks", {}):
            refs.append(StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": token, "manifest": manifest_id, "file": str(path)}),
            ))
        return refs

    async def health_check(self) -> bool:
        try:
            await self._ensure_pw_file()
            proc = await asyncio.create_subprocess_exec(
                "ansible-vault", "--version",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            await proc.communicate()
            return proc.returncode == 0
        except Exception:
            return False

    async def close(self) -> None:
        if self._pw_file and self._pw_file.exists():
            try:
                self._pw_file.unlink()
            except OSError:
                pass
        self._pw_file = None
