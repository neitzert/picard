"""DVC artifact adapter -- stores chunks as params.yaml keys in a DVC repo.

Each chunk is stored as a key in a YAML params file. No DVC daemon
required; reads and writes directly manipulate the YAML file.

Requires: dvc (for health_check; the adapter itself uses PyYAML)
"""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "dvc-artifact"
_API_DOCS_URL  = "https://dvc.org/doc"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:df34ad6cc39eb6e1"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class DvcArtifactAdapter(Adapter):

    def __init__(
        self,
        *,
        repo_path: str = "",
        params_file: str = "picard_params.yaml",
    ) -> None:
        self._repo_path = Path(repo_path) if repo_path else Path.home() / ".picard" / "dvc-store"
        self._params_file = self._repo_path / params_file

    def _ensure_dir(self) -> None:
        self._repo_path.mkdir(parents=True, exist_ok=True)

    def _load_params(self) -> dict:
        try:
            import yaml
            if self._params_file.exists():
                with open(self._params_file) as f:
                    return yaml.safe_load(f) or {}
        except Exception:
            pass
        return {}

    def _save_params(self, params: dict) -> None:
        import yaml
        self._ensure_dir()
        with open(self._params_file, "w") as f:
            yaml.safe_dump(params, f, default_flow_style=False, allow_unicode=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "dvc", "type": "data-versioning"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import asyncio
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)

        def _write():
            params = self._load_params()
            params[f"picard_{token}"] = {
                "chunk": encoded_chunk,
                "manifest_id": manifest_id,
            }
            self._save_params(params)
            return str(self._params_file)

        path = await asyncio.to_thread(_write)
        loc = json.dumps({"path": path, "token": token})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import asyncio
        loc = json.loads(ref.location)
        token = loc["token"]

        def _read():
            params = self._load_params()
            entry = params.get(f"picard_{token}")
            if entry is None:
                raise KeyError(f"chunk {token} not found")
            return entry["chunk"] if isinstance(entry, dict) else str(entry)

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import asyncio
        loc = json.loads(ref.location)
        token = loc["token"]

        def _delete():
            params = self._load_params()
            key = f"picard_{token}"
            if key not in params:
                return False
            del params[key]
            self._save_params(params)
            return True

        return await asyncio.to_thread(_delete)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import asyncio

        def _list():
            params = self._load_params()
            refs = []
            for key, value in params.items():
                if not key.startswith("picard_"):
                    continue
                if not isinstance(value, dict):
                    continue
                if value.get("manifest_id") != manifest_id:
                    continue
                token = key[len("picard_"):]
                loc = json.dumps({"path": str(self._params_file), "token": token})
                refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
            return refs

        return await asyncio.to_thread(_list)

    async def health_check(self) -> bool:
        try:
            import shutil
            import yaml  # noqa: F401
            self._ensure_dir()
            # dvc CLI optional for health; yaml is mandatory
            return True
        except Exception:
            return False
